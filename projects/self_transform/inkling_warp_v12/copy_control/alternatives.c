/* Immutable BF16 backup and sparse error correction controls. Reuse the exact
 * arithmetic and hash implementation of the original registered experiment. */
#include "../narrow_cpu/registered.c"

typedef struct {
    float d[COLS];
    uint16_t x[COLS];
    uint16_t y[COLS];
} Tile;
size_t alternative_work(void){return sizeof(Tile);}

static inline void forget(Tile *w){
    volatile unsigned char *p=(volatile unsigned char *)w;
    for(size_t i=0;i<sizeof(Tile);i++)p[i]=0;
}

#ifdef __AVX512F__
static inline __m512i nearest16(__m256i y,__m512 d){
    __m512 high=_mm512_cvtph_ps(y);
    __m512 raw=_mm512_mask_sub_ps(high,_mm512_cmp_ps_mask(d,_mm512_setzero_ps(),_CMP_NEQ_OQ),high,d);
    __m512i v=_mm512_castps_si512(raw);
    __m512i parity=_mm512_and_si512(_mm512_set1_epi32(1),_mm512_srli_epi32(v,16));
    return _mm512_srli_epi32(_mm512_add_epi32(v,_mm512_add_epi32(_mm512_set1_epi32(32767),parity)),16);
}
static inline __m256i half16(__m512i g,__m512 d){
    __m512 x=_mm512_castsi512_ps(_mm512_slli_epi32(g,16));
    __m512 value=_mm512_mask_add_ps(x,_mm512_cmp_ps_mask(d,_mm512_setzero_ps(),_CMP_NEQ_OQ),x,d);
    return _mm512_cvtps_ph(value,_MM_FROUND_TO_NEAREST_INT|_MM_FROUND_NO_EXC);
}
static inline void predict(uint16_t *restrict out,const uint16_t *restrict active,const float *restrict d){
    for(unsigned j=0;j<COLS;j+=16){
        __m256i y=_mm256_loadu_si256((const __m256i *)(active+j));
        __m512i b=nearest16(y,_mm512_loadu_ps(d+j));
        _mm256_storeu_si256((__m256i *)(out+j),_mm512_cvtepi32_epi16(b));
    }
}
static inline unsigned render(uint16_t *restrict dest,const uint16_t *restrict base,
                              const float *restrict d,int correct,uint32_t *fix,unsigned space){
    unsigned n=0;
    for(unsigned j=0;j<COLS;j+=16){
        __m512i g=_mm512_cvtepu16_epi32(_mm256_loadu_si256((const __m256i *)(base+j)));
        __m512 z=_mm512_loadu_ps(d+j);
        __m256i y=half16(g,z);
        _mm256_storeu_si256((__m256i *)(dest+j),y);
        if(correct){
            __m512i bad=_mm512_xor_si512(g,nearest16(y,z));
            __mmask16 mask=_mm512_cmpneq_epi32_mask(bad,_mm512_setzero_si512());
            if(mask){
                unsigned m=__builtin_popcount(mask);
                if(fix){
                    if(n+m>space)return COLS+1u;
                    __m512i cols=_mm512_add_epi32(_mm512_set1_epi32(j),
                         _mm512_setr_epi32(0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15));
                    __m512i codes=_mm512_or_si512(cols,_mm512_slli_epi32(bad,16));
                    _mm512_mask_compressstoreu_epi32(fix+n,mask,codes);
                }
                n+=m;
            }
        }
    }
    return n;
}
#else
static inline uint16_t estimate(uint16_t y,float d){
    float v=expand(y,HALF);
    return rounded(d==0.f?v:v-d,BF);
}
static inline void predict(uint16_t *restrict out,const uint16_t *restrict active,const float *restrict d){
    for(unsigned i=0;i<COLS;i++)out[i]=estimate(active[i],d[i]);
}
static inline unsigned render(uint16_t *restrict dest,const uint16_t *restrict base,
                              const float *restrict d,int correct,uint32_t *fix,unsigned space){
    unsigned n=0;
    for(unsigned j=0;j<COLS;j++){
        dest[j]=ordinary(base[j],d[j],HALF);
        if(correct){
            unsigned bad=base[j]^estimate(dest[j],d[j]);
            if(bad){
                if(fix){
                    if(n>=space)return COLS+1u;
                    fix[n]=j|(bad<<16);
                }
                ++n;
            }
        }
    }
    return n;
}
#endif

/* No inverse accesses the original. restore() only sees a current row, the
 * active factor product and the strictly increasing correction entries. */
static inline int restore(uint16_t *out,const uint16_t *y,const float *d,
                          const uint32_t *codes,unsigned n){
    predict(out,y,d);
    unsigned lower=0;
    for(unsigned i=0;i<n;i++){
        unsigned j=codes[i]&65535u,bits=codes[i]>>16;
        if(j>=COLS||j<lower||!bits)return 1;
        out[j]^=bits;
        lower=j+1;
    }
    return 0;
}

/* Determine the exact maximum stripe capacity for registration. */
int extent(const uint16_t *src,const float *f,int mask,uint32_t *counts){
    if(!fp_ok()||mask<1||mask>15)return -1;
    int err=0;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:err)
#endif
    for(int h=0;h<SEGMENTS;h++){
        Tile u;
        unsigned n=0;
        if(!fp_ok())err|=1;
        for(unsigned j=0;j<PER_SEGMENT;j++){
            unsigned row=PER_SEGMENT*h+j;
            products(f,row/NROW,row%NROW,mask,u.d);
            n+=render(u.y,src+row*COLS,u.d,1,NULL,0);
        }
        counts[h]=n;
        forget(&u);
    }
    return err;
}

static inline int stripe_job(uint16_t *w,const uint16_t *original,const float *f,
                 unsigned old,unsigned dest,unsigned h,uint32_t cap,
                 const uint32_t *from,uint32_t *to,uint8_t *leaves){
    Tile tile;
    unsigned a=0,b=0;
    if(!fp_ok())return 1;
    if(to)memset(to,0,sizeof(uint32_t)*(PER_SEGMENT+cap));
    for(unsigned j=0;j<PER_SEGMENT;j++){
        unsigned slot=PER_SEGMENT*h+j;
        uint16_t *row=w+COLS*slot;
        if(original){
            products(f,slot/NROW,slot%NROW,dest,tile.d);
            render(row,original+slot*COLS,tile.d,0,NULL,0);
        }else{
            if(old){
                products(f,slot/NROW,slot%NROW,old,tile.d);
                unsigned n=from[j];
                if(n>COLS||n>cap-a||restore(tile.x,row,tile.d,from+PER_SEGMENT+a,n))return 2;
                a+=n;
            }else memcpy(tile.x,row,sizeof(tile.x));
            if(dest){
                products(f,slot/NROW,slot%NROW,dest,tile.d);
                unsigned m=render(row,tile.x,tile.d,1,to+PER_SEGMENT+b,cap-b);
                if(m>COLS||m>cap-b)return 4;
                to[j]=m;
                b+=m;
            }else memcpy(row,tile.x,sizeof(tile.x));
        }
        if((j+1)%ROWSPERLEAF==0)
            leaf(row-COLS*(ROWSPERLEAF-1),leaves+32u*(slot/ROWSPERLEAF));
    }
    forget(&tile);
    return 0;
}

/* Like transfer_checked, exclusive access to a registered edge is required.
 * Never resume service on an error or on an unexpected hash. */
int transfer_extra(uint16_t *x,const uint16_t *saved,const float *f,int old,int dest,unsigned cap,
                   uint32_t *read,uint32_t *write,uint8_t *leaves,uint8_t *hash){
    if(!fp_ok()||old<0||old>15||dest<0||dest>15||dest==old)return -1;
    if(saved){
        if(read||write||x==saved||!dest||cap)return -2;
    }else if(!read||!write||read==write||cap>PER_SEGMENT*COLS)return -3;
    int err=0;
    unsigned span=PER_SEGMENT+cap;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:err)
#endif
    for(int h=0;h<SEGMENTS;h++){
        err|=stripe_job(x,saved,f,old,dest,h,cap,read?read+h*span:NULL,write?write+h*span:NULL,leaves);
    }
    root(leaves,NULL,hash);
    if(write){
        sum256(write,span*SEGMENTS*sizeof(uint32_t),hash+96);
        memset(read,0,span*SEGMENTS*sizeof(uint32_t));
    }
    return err;
}
