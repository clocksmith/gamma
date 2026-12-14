/* Same 2^-23 partial bijection as pair.c. Version 1 supports o_proj in
 * [row,3072] storage. Backend receives an exclusively held projection.
 * Fallback preflight is always the earlier scalar implementation. */
#include "pair.c"
#ifdef __APPLE__
#include <CommonCrypto/CommonDigest.h>
#else
#include <openssl/sha.h>
#endif
#ifdef __AVX512F__
#include <immintrin.h>
#endif

/* A fixed-size byte slice of one site, always a whole number of rows. */
enum { ROWS=16, CHUNK=ROWS*W, BYTES=CHUNK*sizeof(float) };

static inline void hash_leaf(const void *src,uint8_t *out) {
#ifdef __APPLE__
    CC_SHA256(src,BYTES,out);
#else
    (void)SHA256(src,BYTES,out);
#endif
}

int fp_tree(const float *w,int height,uint8_t *out) {
    if(!w || !out || height<=0 || height>H || height%ROWS)return -1;
#ifdef _OPENMP
    #pragma omp parallel for schedule(static)
#endif
    for(int j=0;j<height/ROWS;j++)hash_leaf(w+j*CHUNK,out+j*32);
    return 0;
}

int fp_max(const float *w,int height) {
    int bad=0,high=0;
    if(!w || height<=0 || height>H || height%ROWS)return -1;
#ifdef _OPENMP
    #pragma omp parallel for schedule(static) reduction(+:bad) reduction(max:high)
#endif
    for(int j=0;j<height*W;j++){
        int32_t u=0;
        int ok=read_code(w[j],&u);
        bad+=ok<0;
        if(ok>0 && abs(u)>high)high=abs(u);
    }
    return bad?-1:high;
}

int vector_level(void) {
#ifdef __AVX512F__
    return 512;
#else
    return 0;
#endif
}

#ifdef __AVX512F__

typedef __m512i vec;
typedef struct {
    int32_t a[WIDTH],b[WIDTH],c[WIDTH],p[WIDTH],q[WIDTH],dx[WIDTH],dy[WIDTH];
} Plane;

/* Build coefficients once per operation, not once per matrix entry. */
static inline void prepare_plane(const Instruction *op,Plane *w){
    int turn=op->mode==TURN || op->mode==BOTH;
    int real=op->mode==REAL;
    int wave_on=op->mode==WAVE || op->mode==BOTH;
    for(int j=0;j<WIDTH;j++){
        const int8_t *v=op->factors+H+5*j;
        w->a[j]=(turn||real)?16*v[0]:0;
        w->b[j]=turn?sine_coeff(w->a[j]):(real?16*v[1]:0);
        w->c[j]=turn?w->a[j]:(real?16*v[2]:0);
        w->p[j]=wave_on?v[1]:0;
        w->q[j]=wave_on?v[2]:0;
        w->dx[j]=v[3];
        w->dy[j]=v[4];
    }
}

static inline vec vv(int x){return _mm512_set1_epi32(x);}
static inline vec add(vec x,vec y){return _mm512_add_epi32(x,y);}
static inline vec sub(vec x,vec y){return _mm512_sub_epi32(x,y);}
static inline vec mul(vec x,vec y){return _mm512_mullo_epi32(x,y);}
static inline vec va(vec x,vec y){return _mm512_and_si512(x,y);}
static inline vec get(const int32_t *v){return _mm512_loadu_si512(v);}
static inline vec scale14(vec x,vec a){
    /* Exact quotient/remainder decomposition, even for negative x.
       floor((a*x+8192-negative)/16384) gives ties away from zero. */
    vec hi=_mm512_srai_epi32(x,14),lo=va(x,vv(16383));
    vec sign=_mm512_srai_epi32(_mm512_xor_si512(x,a),31);
    vec part=add(mul(lo,a),add(vv(8192),sign));
    return add(mul(hi,a),_mm512_srai_epi32(part,14));
}

static inline vec periodic(vec x,vec a,const int32_t *lut) {
    vec index=va(_mm512_srli_epi32(add(x,vv(512)),10),vv(1023));
    vec b=_mm512_i32gather_epi32(index,lut,4);
    vec p=mul(b,a);
    /* /64 after cancellation of the 256 grid-unit factor */
    return _mm512_srai_epi32(add(p,add(vv(32),_mm512_srai_epi32(p,31))),6);
}

static inline vec integer(vec original,__mmask16 *mask) {
    vec mag=va(original,vv(INT_MAX));
    __mmask16 valid=_mm512_cmp_epi32_mask(mag,vv(0x40000000),_MM_CMPINT_LT);
    valid &= _mm512_cmp_epi32_mask(mag,vv(0x34000000),_MM_CMPINT_GE) |
             _mm512_cmpeq_epi32_mask(original,vv(0));
    __m512 scaled=_mm512_maskz_mul_ps(valid,_mm512_castsi512_ps(original),_mm512_set1_ps(GRID));
    vec code=_mm512_cvttps_epi32(scaled);
    *mask &= valid & _mm512_cmp_ps_mask(scaled,_mm512_cvtepi32_ps(code),_CMP_EQ_OQ);
    return code;
}

static inline vec shifted(vec old,vec q,__mmask16 mask){
    __m512 v=_mm512_mul_ps(_mm512_cvtepi32_ps(q),_mm512_set1_ps(1.f/GRID));
    return _mm512_mask_mov_epi32(old,mask,_mm512_castps_si512(v));
}

static inline void chunk(float *x0,float *y0,int adj,int j,const Plane *p,
                         const Instruction *ops,const vec *rows,int count,const int32_t *lut){
    vec x=_mm512_loadu_si512(x0), y=_mm512_loadu_si512(y0);
    if(adj){
        vec a=_mm512_setr_epi32(0,2,4,6,8,10,12,14,16,18,20,22,24,26,28,30);
        vec u=_mm512_permutex2var_epi32(x,a,y);
        y=_mm512_permutex2var_epi32(x,add(a,vv(1)),y);
        x=u;
    }
    __mmask16 eligible=65535;
    vec ax=integer(x,&eligible),ay=integer(y,&eligible);
    for(int k=0;k<count;k++){
        int mode=ops[k].mode;
        int linear=mode==TURN || mode==REAL || mode==BOTH;
        int harmonic=mode==WAVE || mode==BOTH;
        vec dx=mul(rows[k],get(p[k].dx+j)),dy=mul(rows[k],get(p[k].dy+j));
        if(ops[k].sign==1){
            if(linear){
                ax=sub(ax,scale14(ay,get(p[k].a+j)));
                ay=add(ay,scale14(ax,get(p[k].b+j)));
                ax=sub(ax,scale14(ay,get(p[k].c+j)));
            }
            if(harmonic){
                ax=add(ax,periodic(ay,get(p[k].p+j),lut));
                ay=add(ay,periodic(ax,get(p[k].q+j),lut));
            }
            ax=add(ax,dx);ay=add(ay,dy);
        }else{
            ax=sub(ax,dx);ay=sub(ay,dy);
            if(harmonic){
                ay=sub(ay,periodic(ax,get(p[k].q+j),lut));
                ax=sub(ax,periodic(ay,get(p[k].p+j),lut));
            }
            if(linear){
                ax=add(ax,scale14(ay,get(p[k].c+j)));
                ay=sub(ay,scale14(ax,get(p[k].b+j)));
                ax=add(ax,scale14(ay,get(p[k].a+j)));
            }
        }
    }
    x=shifted(x,ax,eligible); y=shifted(y,ay,eligible);
    if(adj){
        vec a=_mm512_setr_epi32(0,16,1,17,2,18,3,19,4,20,5,21,6,22,7,23);
        vec u=_mm512_permutex2var_epi32(x,a,y);
        y=_mm512_permutex2var_epi32(x,add(a,vv(8)),y);x=u;
    }
    _mm512_storeu_si512(x0,x);_mm512_storeu_si512(y0,y);
}

static void process(float *dst,int low,int high,const Plane *p,const Instruction *ops,
                    int n,int delta,const int32_t *lut) {
    for(int r=low;r<high;r++){
        vec rows[MAX_OPS];
        for(int k=0;k<n;k++)rows[k]=vv(ops[k].factors[r]*(1<<ops[k].shift));
        float *row=dst+r*W;
        if(delta==1){
            for(int j=0;j<WIDTH;j+=16)chunk(row+2*j,row+2*j+16,1,j,p,ops,rows,n,lut);
        }else{
            for(int i=0;i<W;i+=delta*2){
                for(int j=0;j<delta;j+=16)chunk(row+i+j,row+i+j+delta,0,i/2+j,p,ops,rows,n,lut);
            }
        }
    }
}
#endif

/* Internal to the single-writer host, after range proof or successful preflight.
 * No dynamic allocation after the host authorizes the first write. */
int fp_write(float *w,int h,int n,const Instruction *ops,uint8_t *out) {
    if(!w || !ops || !out || h<=0 || h>H || h%ROWS || n<1 || n>MAX_OPS)return -1;
    int axis=ops[0].axis;
    for(int j=0;j<n;j++){
        if(ops[j].axis<0 || ops[j].axis>2 || !ops[j].factors || abs(ops[j].sign)!=1 ||
            ops[j].mode<0 || ops[j].mode>4 || ops[j].shift<0 || ops[j].shift>5)return -1;
        if(axis!=ops[j].axis)axis=-1;
    }
#ifdef __AVX512F__
    if(axis>=0){
        Plane p[MAX_OPS];
        int32_t lut[1024];
        for(int k=0;k<1024;k++)lut[k]=table[k];
        for(int k=0;k<n;k++)prepare_plane(ops+k,p+k);
        int delta=axis==0?1:(axis==1?64:128);
#ifdef _OPENMP
        #pragma omp parallel for schedule(static)
#endif
        for(int j=0;j<h/ROWS;j++){
            process(w,j*ROWS,(j+1)*ROWS,p,ops,n,delta,lut);
            hash_leaf(w+j*CHUNK,out+j*32);
        }
        return 0;
    }
#else
    (void)axis;
#endif
    int64_t status[4];
    if(lift(w,0,h,n,ops,1,status)!=0)return -1;
    return fp_tree(w,h,out);
}
