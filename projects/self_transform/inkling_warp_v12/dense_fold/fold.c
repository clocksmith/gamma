/* Each marked 512-column run has one guaranteed redundant sign bit per word.
 * All 16 subset sums must fit the predeclared range. The range proof is
 * computed with no write access to the live buffer. No recovery copy. */
#include "../integer_bridge/bridge.c"

enum { SPAN=512, NONE=6 };
_Static_assert(SPAN*NONE==COLS && EMAX-EMIN<32,"tag layout");

static inline unsigned span(uint8_t tag){return tag>>5;}
static inline int exponent(uint8_t tag){return EMIN+(int)(tag&31);}
static inline int valid(uint8_t tag){return span(tag)<=NONE&&exponent(tag)<=EMAX;}
static inline int signed15(uint16_t v){return (int)(v&32767u)-((v&16384u)?32768:0);}

static int hide(uint16_t *q,const uint8_t *tag,const Payload *s){
    unsigned cursor=0;
    for(unsigned r=0;r<ROWSPERLEAF;r++){
        if(!valid(tag[r]))return 1;
        unsigned seg=span(tag[r]);
        if(seg==NONE)continue;
        if(cursor>=s->size)return 1;
        uint16_t *v=q+r*COLS+seg*SPAN;
        for(unsigned j=0;j<SPAN;j++){
            if(signext(v[j])!=signed15(v[j]))return 2;
            unsigned b=cursor<s->size?next_field(s,&cursor,1):0;
            v[j]=(uint16_t)((v[j]&32767u)|(b<<15));
        }
    }
    return cursor!=s->size;
}

static int recover(uint16_t *q,const uint8_t *tag,const int8_t *e,Payload *s){
    memset(s,0,sizeof(*s));
    for(unsigned r=0;r<ROWSPERLEAF;r++){
        if(!valid(tag[r]))return 1;
        unsigned seg=span(tag[r]);
        if(seg==NONE)continue;
        uint16_t *v=q+r*COLS+seg*SPAN;
        for(unsigned j=0;j<SPAN;j++){
            if(append_field(s,v[j]>>15,1))return 2;
            v[j]=(uint16_t)signed15(v[j]);
        }
    }
    /* Infer the bit count after removing the deltas. Check padding. */
    unsigned count=0;
    for(unsigned r=0;r<ROWSPERLEAF;r++){
        for(unsigned k=0;k<COLS;k++){
            unsigned m=mag(signext(q[r*COLS+k]));
            if(m<=128u)count+=interval(m,e[r]).b;
        }
    }
    if(count>s->size||s->size-count>=SPAN)return 4;
    for(unsigned p=count;p<s->size;p++)if((s->bytes[p>>3]>>(p&7))&1)return 8;
    s->size=count;
    return decode_leaf(q,e,SIDE,s);
}

static int register_block(const uint16_t *w,const float *f,unsigned slot,
                          uint8_t *tag,unsigned *ledger,int32_t *bounds){
    GridProof p;
    int8_t e[ROWSPERLEAF];
    if(!fp_ok()||choose_rows(w,e))return 1;
    int err=0;
    if(encode_leaf(p.base,w,e,SIDE,&p.record,NULL)){err=2;goto done;}
    int64_t low=0,high=0;
    unsigned available=0,marked=0;
    for(unsigned j=0;j<ROWSPERLEAF;j++){
        unsigned row=slot*ROWSPERLEAF+j;
        for(unsigned k=0;k<COLS;k++)p.minima[k]=p.maxima[k]=signext(p.base[j*COLS+k]);
        for(unsigned packet=0;packet<4;packet++){
            products(f,row/NROW,row%NROW,1u<<packet,p.delta);
            for(unsigned k=0;k<COLS;k++){
                if(!shift_word(p.delta[k])){err=4;goto done;}
                int64_t d=(int64_t)nearbyintf(p.delta[k]*power2(-e[j]));
                if(d<0)p.minima[k]+=d;
                else p.maxima[k]+=d;
            }
        }
        unsigned first=NONE;
        for(unsigned a=0;a<NONE;a++){
            int safe=1;
            for(unsigned i=a*SPAN;i<(a+1)*SPAN;i++){
                if(p.minima[i]<low)low=p.minima[i];
                if(p.maxima[i]>high)high=p.maxima[i];
                if(p.minima[i]<-16384||p.maxima[i]>16383)safe=0;
            }
            if(safe&&first==NONE)first=a;
        }
        if(first<NONE)available+=SPAN;
        if(marked*SPAN>=p.record.size)first=NONE;
        if(first<NONE)marked++;
        tag[j]=(uint8_t)((first<<5)|(unsigned)(e[j]-EMIN));
    }
    if(low<-32768||high>32767){err=8;goto done;}
    if(available<p.record.size){err=16;goto done;}
    ledger[0]=available;
    ledger[1]=p.record.size;
    ledger[2]=marked;
    bounds[0]=(int32_t)low;
    bounds[1]=(int32_t)high;
    if(hide(p.base,tag,&p.record)||recover(p.base,tag,e,&p.record)||
       memcmp(p.base,w,sizeof(p.base)))err=32;
done:
    discard(&p,sizeof(p));
    return err;
}

int dense_check(const uint16_t *w,const float *f,uint8_t *tags,
                unsigned *ledger,int32_t *limits){
    if(!fp_ok())return -1;
    int err=0;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:err)
#endif
    for(int i=0;i<LEAVES;i++)err|=register_block(w+i*BLOCK,f,i,tags+i*ROWSPERLEAF,
                                                  ledger+3*i,limits+2*i);
    return err;
}

/* Keep only the 512 flag bits across a reuse of the original mover.
 * The low 15 bits of integer addition are independent of the high bit.
 * Sign extension is needed at a read, never to compute these low bits. */
typedef struct { uint16_t flags[SPAN/16]; } Marks;
static inline void add(uint16_t *row,const float *f,unsigned index,
                       uint8_t tag,unsigned before,unsigned after){
    unsigned s=span(tag);
    Marks m;
    uint16_t *v=row+s*SPAN;
    if(s<NONE){
        for(unsigned j=0;j<SPAN;j+=16){
#if defined(__AVX512VL__) && defined(__AVX512BW__)
            m.flags[j/16]=_mm256_movepi16_mask(_mm256_loadu_si256((const __m256i *)(v+j)));
#else
            unsigned a=0;
            for(unsigned k=0;k<16;k++)a|=(unsigned)(v[j+k]>>15)<<k;
            m.flags[j/16]=(uint16_t)a;
#endif
        }
    }
    update_row(row,f,index/NROW,index%NROW,exponent(tag),before,after);
    if(s<NONE){
        for(unsigned j=0;j<SPAN;j+=16){
#if defined(__AVX512VL__) && defined(__AVX512BW__)
            __m256i raw=_mm256_loadu_si256((const __m256i *)(v+j));
            __m256i high=_mm256_maskz_set1_epi16(m.flags[j/16],INT16_MIN);
            __m256i low=_mm256_and_si256(raw,_mm256_set1_epi16(32767));
            _mm256_storeu_si256((__m256i *)(v+j),_mm256_or_si256(high,low));
#else
            for(unsigned k=0;k<16;k++)
                v[j+k]=(uint16_t)((v[j+k]&32767u)|((m.flags[j/16]>>k&1u)<<15));
#endif
        }
        discard(&m,sizeof(m));
    }
}

static int move_block(uint16_t *w,const float *f,unsigned block,const uint8_t *tags,
                      int before,int after,uint8_t *hash){
    Payload s;
    int8_t e[ROWSPERLEAF];
    if(!fp_ok())return 1;
    if(before<0||after<0)for(unsigned i=0;i<ROWSPERLEAF;i++)e[i]=(int8_t)exponent(tags[i]);
    if(before<0){
        int err=encode_leaf(w,w,e,SIDE,&s,NULL)||hide(w,tags,&s);
        discard(&s,sizeof(s));
        if(err)return 2;
        before=0;
    }
    int next=after<0?0:after;
    if(before!=next)for(unsigned r=0;r<ROWSPERLEAF;r++)
        add(w+r*COLS,f,block*ROWSPERLEAF+r,tags[r],before,next);
    if(after<0){
        int err=recover(w,tags,e,&s);
        discard(&s,sizeof(s));
        if(err)return 4;
    }
    leaf(w,hash);
    return 0;
}

int dense_move(uint16_t *w,const float *f,int before,int after,const uint8_t *tags,
               uint8_t *leaves,uint8_t *out){
    if(before< -1||after< -1||before>15||after>15||before==after||!fp_ok())return -1;
    for(unsigned i=0;i<NROW*NSITES;i++)if(!valid(tags[i]))return -2;
    int status=0;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:status)
#endif
    for(int i=0;i<LEAVES;i++)
        status|=move_block(w+i*BLOCK,f,i,tags+i*ROWSPERLEAF,before,after,leaves+i*32);
    if(!status)state_stamp(leaves,(const int8_t *)tags,NULL,NULL,0,out);
    return status;
}
