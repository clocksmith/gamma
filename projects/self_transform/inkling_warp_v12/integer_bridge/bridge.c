/* Single owner, immutable programs, accepted family of masks. Preflight has
 * no write access to the input. The moving kernel receives no clean source.
 * Include the arithmetic and digest operations of the registered CPU test. */
#include "codec.h"

typedef struct {
    uint16_t base[BLOCK];
    int64_t minima[COLS],maxima[COLS];
    float delta[COLS];
    Payload record;
} GridProof;

size_t bridge_work(void){return sizeof(Payload);}
size_t bridge_preflight(void){return sizeof(GridProof);}

static inline void discard(void *w,size_t n){
    volatile uint8_t *p=w;
    for(size_t i=0;i<n;i++)p[i]=0;
}

static int prove(const uint16_t *w,const float *f,int mode,unsigned slot,int8_t *exponents,
                 unsigned *ledger,int32_t *limits){
    GridProof p;
    int error=0;
    if(!fp_ok()||choose_rows(w,exponents))return 1;
    if(encode_leaf(p.base,w,exponents,mode,&p.record,ledger)){
        error=2;
        goto done;
    }
    int64_t low=0,high=0;
    for(unsigned j=0;j<ROWSPERLEAF;j++){
        unsigned row=slot*ROWSPERLEAF+j;
        for(unsigned k=0;k<COLS;k++)
            p.minima[k]=p.maxima[k]=signext(p.base[j*COLS+k]);
        float scale=power2(-exponents[j]);
        for(unsigned packet=0;packet<4;packet++){
            products(f,row/NROW,row%NROW,1u<<packet,p.delta);
            for(unsigned i=0;i<COLS;i++){
                float d=p.delta[i];
                if(!shift_word(d)){error=4;goto done;}
                int64_t u=(int64_t)nearbyintf(d*scale);
                if(u<0)p.minima[i]+=u;
                else p.maxima[i]+=u;
            }
        }
        for(unsigned i=0;i<COLS;i++){
            if(p.minima[i]<low)low=p.minima[i];
            if(p.maxima[i]>high)high=p.maxima[i];
        }
    }
    if(low<-32768||high>32767){error=8;goto done;}
    limits[0]=(int32_t)low;
    limits[1]=(int32_t)high;
    if(mode!=PLAIN&&(decode_leaf(p.base,exponents,mode,&p.record)||
                    memcmp(p.base,w,sizeof(p.base))))error=16;
done:
    discard(&p,sizeof(p));
    return error;
}

int bridge_check(const uint16_t *w,const float *f,int mode,int8_t *exponents,
                 unsigned *ledger,int32_t *limits){
    if(mode<PLAIN||mode>INSIDE||!fp_ok())return -1;
    int err=0;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:err)
#endif
    for(int i=0;i<LEAVES;i++)
        err|=prove(w+i*BLOCK,f,mode,i,exponents+i*ROWSPERLEAF,ledger+3*i,limits+2*i);
    return err;
}

/* The fixed factor sum is rounded ONCE per adapter, so leaving one member
 * installed requires no reads of its factor coordinates during a change. */
static inline void update_row(uint16_t *words,const float *f,unsigned site,unsigned row,int e,
                              unsigned before,unsigned after){
    unsigned changes=before^after;
    const float *left[4],*right[4];
    float scale[4];
    unsigned n=0;
    while(changes){
        unsigned a=(unsigned)__builtin_ctz(changes);
        left[n]=f+(NSITES*a+site)*PER;
        right[n]=left[n]+COLS*FRANK+FRANK*row;
        scale[n]=((after>>a)&1u)?power2(-e):-power2(-e);
        n++;
        changes&=changes-1;
    }
#ifdef __AVX512F__
    for(unsigned j=0;j<COLS;j+=16){
        __m512i q=_mm512_cvtepi16_epi32(_mm256_loadu_si256((const __m256i *)(words+j)));
        for(unsigned a=0;a<n;a++){
            __m512 d=_mm512_setzero_ps();
            for(unsigned k=0;k<FRANK;k++){
                __m512 u=_mm512_set1_ps(right[a][k]);
                __m512 v=_mm512_loadu_ps(left[a]+k*COLS+j);
                d=_mm512_add_ps(d,_mm512_mul_ps(u,v));
            }
            __m512 scaled=_mm512_mul_ps(d,_mm512_set1_ps(scale[a]));
            q=_mm512_add_epi32(q,_mm512_cvtps_epi32(scaled));
        }
        _mm256_storeu_si256((__m256i *)(words+j),_mm512_cvtepi32_epi16(q));
    }
#else
    for(unsigned a=0;a<n;a++){
        const float *x=left[a],*y=right[a];
        for(unsigned j=0;j<COLS;j++){
            float d=0.0f;
            for(unsigned k=0;k<FRANK;k++)d+=y[k]*x[j+k*COLS];
            int q=signext(words[j])+(int)nearbyintf(d*scale[a]);
            words[j]=(uint16_t)q;
        }
    }
#endif
}

/* On input/output choose either the BF16 representation (-1) or an integer
 * subset 0..15. On side-stream moves no corrections are ever needed within
 * the integer family. Only entry and exit read them. */
static inline int change_block(uint16_t *w,const float *f,int mode,int before,int after,
                               unsigned slot,const int8_t *p,uint8_t *index,unsigned bytes,
                               uint8_t *out){
    if(!fp_ok()||bytes>DATA_BYTES)return 1;
    if(before==-1){
        Payload u;
        if(encode_leaf(w,w,p,mode,&u,NULL))return 2;
        if(mode==SIDE){
            if(bytes!=(u.size+7u)/8u)return 4;
            memcpy(index,u.bytes,bytes);
        }
        discard(&u,sizeof(u));
        before=0;
    }
    int next=after<0?0:after;
    if(before!=next){
        for(unsigned r=0;r<ROWSPERLEAF;r++){
            unsigned i=slot*ROWSPERLEAF+r;
            update_row(w+r*COLS,f,i/NROW,i%NROW,p[r],before,next);
        }
    }
    if(after==-1){
        Payload u;
        if(mode==SIDE){
            u.size=bytes*8;
            memcpy(u.bytes,index,bytes);
            memset(index,0,bytes);
        }
        if(decode_leaf(w,p,mode,&u))return 8;
        discard(&u,sizeof(u));
    }
    leaf(w,out);
    return 0;
}

/* Holds only layer digests in 0..95, scale and any stream hash in 96..127.
 * Frame by fixed dimensions. The owner must verify the compared state
 * after every update, with exclusive access and no use after failure. */
static void state_stamp(uint8_t *leaves,const int8_t *e,const uint8_t *side,
                        const uint32_t *offset,uint32_t count,uint8_t *out){
    root(leaves,NULL,out);
    if(!side)sum256(e,NROW*NSITES,out+96);
    else{
        uint8_t a[96];
        sum256(e,NROW*NSITES,a);
        sum256(offset,4*(LEAVES+1),a+32);
        sum256(side,count,a+64);
        sum256(a,96,out+96);
    }
}

int bridge_change(uint16_t *w,const float *f,int mode,int before,int after,
                  const int8_t *e,uint8_t *side,const uint32_t *offset,uint32_t count,
                  uint8_t *leaves,uint8_t *out){
    if(!fp_ok()||mode<PLAIN||mode>INSIDE||before>15||before< -1||after>15||
       after< -1||after==before||(mode==PLAIN&&after<0))return -1;
    if(mode==SIDE){
        if(!side||!offset||offset[0]||offset[LEAVES]!=count)return -2;
        for(unsigned i=0;i<LEAVES;i++)
            if(offset[i+1]<offset[i]||offset[i+1]-offset[i]>DATA_BYTES)return -2;
    }else if(side||offset||count)return -2;
    int err=0;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:err)
#endif
    for(int i=0;i<LEAVES;i++){
        uint8_t *data=side?side+offset[i]:NULL;
        unsigned n=side?offset[i+1]-offset[i]:0;
        err|=change_block(w+i*BLOCK,f,mode,before,after,i,e+i*ROWSPERLEAF,data,n,leaves+32*i);
    }
    if(!err)state_stamp(leaves,e,side,offset,count,out);
    return err;
}
