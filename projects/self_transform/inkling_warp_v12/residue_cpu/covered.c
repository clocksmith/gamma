/* Internal backend. Only called for registered, checked transitions by fine_cpu.py.
 * Registration uses residue.c separately and validates every visited prefix.
 * These functions never choose a target or make a preflight decision. */
#include "packed_gqa.c"

extern int scalar_in(uint32_t,int,int32_t*,int32_t*);
extern int scalar_out(int,int,int,uint32_t*);
extern int residue_gs(float*,int,int,int,const Instruction*,int,int64_t*);
extern int residue_inc(float*,int,int,int,const uint8_t*,const int16_t*,int,int,int,int64_t*);
enum { COVER=3 };

#ifdef __AVX512F__

/* Rare exceptions are converted on demand. There is no index on the model. */
typedef struct {
    int32_t r[16];
    uint16_t rare;
} Frac;

static __attribute__((noinline)) int read_special(vec *q,vec bits,Frac *f) {
    int32_t tmp[16];
    uint32_t words[16];
    _mm512_storeu_si512(tmp,*q);
    _mm512_storeu_si512(words,bits);
    for(unsigned z=f->rare;z;z&=z-1){
        int j=__builtin_ctz(z);
        if(scalar_in(words[j],COVER,&tmp[j],&f->r[j])!=1)return 1;
    }
    *q=_mm512_loadu_si512(tmp);
    return 0;
}

static __attribute__((noinline)) int make_special(vec *encoded,vec q,const Frac *f) {
    int32_t tmp[16];
    uint32_t words[16];
    _mm512_storeu_si512(tmp,q);
    _mm512_storeu_si512(words,*encoded);
    for(unsigned z=f->rare;z;z&=z-1){
        int j=__builtin_ctz(z);
        if(scalar_out(tmp[j],f->r[j],COVER,&words[j]))return 1;
    }
    *encoded=_mm512_loadu_si512(words);
    return 0;
}

static inline int unpack_word(const float *p,vec *q,Frac *f) {
    vec raw=_mm512_loadu_si512(p);
    __mmask16 mask=65535u;
    *q=integer(raw,&mask);
    f->rare=(uint16_t)~mask;
    return f->rare ? read_special(q,raw,f):0;
}

static inline int pack_word(float *p,vec q,const Frac *f){
    vec val=_mm512_castps_si512(_mm512_mul_ps(_mm512_cvtepi32_ps(q),_mm512_set1_ps(1.f/GRID)));
    if(f->rare && make_special(&val,q,f))return 1;
    _mm512_storeu_si512(p,val);
    return 0;
}

static inline int group(float *p,int j,const Layer *values,const Instruction *ops,const vec *rows,
                        int count,const int32_t *lut){
    vec x,y,u,v;
    Frac a,b,c,d;
    if(unpack_word(p,&x,&a)||unpack_word(p+128,&y,&b)||
       unpack_word(p+384,&u,&c)||unpack_word(p+512,&v,&d))return 1;
    for(int k=0;k<count;k++){
        if(!ops[k].axis){
            step(&x,&y,65535,ops+k,values+k,j,rows[k],lut);
            step(&u,&v,65535,ops+k,values+k,j+128,rows[k],lut);
        }else{
            step(&x,&v,65535,ops+k,values+k,j,rows[k],lut);
            step(&u,&y,65535,ops+k,values+k,j+128,rows[k],lut);
        }
    }
    return pack_word(p,x,&a)||pack_word(p+128,y,&b)||
           pack_word(p+384,u,&c)||pack_word(p+512,v,&d);
}

static int row_op(float *w,int row,int n,const Instruction *ops,const Layer *data,const int32_t *lut){
    vec scale[MAX_OPS];
    for(int k=0;k<n;k++)scale[k]=vv(ops[k].factors[row]*(1<<ops[k].shift));
    for(int g=0;g<8;g+=2){
        for(int d=0;d<128;d+=16){
            if(group(w+384*g+d,128*g+d,data,ops,scale,n,lut))return 1;
        }
    }
    return 0;
}
#endif

int covered_write(float *w,int height,int n,const Instruction *ops,uint8_t *digests){
    if(!w||!digests||!ops||height%ROWS||height<1||height>H||n<1||n>MAX_OPS)return -1;
    for(int k=0;k<n;k++){
        if(!ops[k].factors || (ops[k].sign!=1 && ops[k].sign!=-1) ||
           ops[k].shift<0 || ops[k].shift>5 || ops[k].axis<0 || ops[k].axis>1 ||
           ops[k].mode<0 || ops[k].mode>4)return -1;
    }
#ifdef __AVX512F__
    Layer values[MAX_OPS];
    int32_t lut[1024];
    for(int i=0;i<1024;i++)lut[i]=table[i];
    for(int k=0;k<n;k++)prepare(ops+k,values+k);
    int failed=0;
#ifdef _OPENMP
    #pragma omp parallel for schedule(static) reduction(|:failed)
#endif
    for(int j=0;j<height/ROWS;j++){
        for(int r=j*ROWS;r<j*ROWS+ROWS;r++)failed|=row_op(w+r*W,r,n,ops,values,lut);
        hash_leaf(w+j*CHUNK,digests+j*32);
    }
    return failed;
#else
    int64_t counts[5];
    if(residue_gs(w,height,COVER,n,ops,1,counts)||counts[0]||counts[1]||counts[2])return 1;
    return fp_tree(w,height,digests);
#endif
}

int covered_add(float *w,int h,int count,const uint8_t *row,const int16_t *lut,int paired,
                int sign,uint8_t *digests){
    if(!w||!digests||!row||!lut||h%ROWS||h<1||h>H||count<1||count>255||
       (paired!=0&&paired!=1)||(sign!=1&&sign!=-1))return -1;
    for(int i=0;i<h;i++)if(row[i]>=count)return -1;
#ifdef __AVX512F__
    int failed=0;
#ifdef _OPENMP
    #pragma omp parallel for schedule(static) reduction(|:failed)
#endif
    for(int j=0;j<h/ROWS;j++){
        for(int r=j*ROWS;r<j*ROWS+ROWS;r++){
            const int16_t *v=lut+row[r]*W;
            for(int g=0;g<W;g+=384)for(int k=g;k<g+(paired?256:384);k+=16){
                float *p=w+r*W+k;
                vec x;
                Frac f;
                if(unpack_word(p,&x,&f)){failed|=1;continue;}
                vec z=_mm512_cvtepi16_epi32(_mm256_loadu_si256((const __m256i *)(v+k)));
                failed|=pack_word(p,sign>0?add(x,z):sub(x,z),&f);
            }
        }
        hash_leaf(w+j*CHUNK,digests+j*32);
    }
    return failed;
#else
    int64_t counts[5];
    if(residue_inc(w,h,COVER,count,row,lut,paired,sign,1,counts)||
       counts[0]||counts[1]||counts[2])return 1;
    return fp_tree(w,h,digests);
#endif
}
