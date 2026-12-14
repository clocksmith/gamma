/* Inference only, one projection. There is no decoded row/matrix workspace.
 * Per request the caller provides r floats for the optional unmerged factors.
 * Compile without fast-math. AVX512 fma is explicit and shared by both arms. */
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#ifdef __AVX512F__
#include <immintrin.h>
#endif
#ifdef _OPENMP
#include <omp.h>
#endif

enum { H=2304, W=3072, MAX_ROWS=900, MAX_R=16, GROUP=8 };

int wide16(void) {
#ifdef __AVX512F__
    return 512;
#else
    return 0;
#endif
}

int readers(void) {
    int n=1;
#ifdef _OPENMP
#pragma omp parallel
    {
#pragma omp single
        n=omp_get_num_threads();
    }
#endif
    return n;
}

static inline float unpack16(uint16_t w,int half) {
    if(half) {
        _Float16 a;
        memcpy(&a,&w,sizeof(w));
        return (float)a;
    }
    uint32_t v=(uint32_t)w<<16;
    float f;
    memcpy(&f,&v,4);
    return f;
}

static inline float reduce_float(const float *x,const float *w) {
#ifdef __AVX512F__
    __m512 r=_mm512_setzero_ps();
    for(int j=0;j<W;j+=16)
        r=_mm512_fmadd_ps(_mm512_loadu_ps(x+j),_mm512_loadu_ps(w+j),r);
    return _mm512_reduce_add_ps(r);
#else
    float r[16]={0};
    for(int j=0;j<W;j++)r[j&15]+=x[j]*w[j];
    float sum=0;
    for(int j=0;j<16;j++)sum+=r[j];
    return sum;
#endif
}

static inline void dot(const uint16_t *w,int half,const float *x,int n,float *z) {
#ifdef __AVX512F__
    __m512 r[GROUP];
    for(int i=0;i<n;i++)r[i]=_mm512_setzero_ps();
    for(int j=0;j<W;j+=16) {
        __m256i u=_mm256_loadu_si256((const __m256i *)(w+j));
        __m512 a=half?_mm512_cvtph_ps(u):
                _mm512_castsi512_ps(_mm512_slli_epi32(_mm512_cvtepu16_epi32(u),16));
        for(int i=0;i<n;i++)r[i]=_mm512_fmadd_ps(_mm512_loadu_ps(x+i*W+j),a,r[i]);
    }
    for(int i=0;i<n;i++)z[i]=_mm512_reduce_add_ps(r[i]);
#else
    float r[GROUP][16]={{0}};
    for(int j=0;j<W;j++) {
        float a=unpack16(w[j],half);
        for(int i=0;i<n;i++)r[i][j&15]+=x[i*W+j]*a;
    }
    for(int i=0;i<n;i++){
        float a=0;
        for(int j=0;j<16;j++)a+=r[i][j];
        z[i]=a;
    }
#endif
}

int apply16(const uint16_t *restrict w,int half,const float *restrict x,
            int n,int h,int dim,const float *restrict a,const float *restrict b,int rank,
            float *restrict hidden,float *restrict out) {
    if(!w||!x||!out||(half!=0&&half!=1)||n<=0||n>MAX_ROWS||
       h!=H||dim!=W||rank<0||rank>MAX_R)return -1;
    if(rank&&(!a||!b||!hidden))return -2;
    int stride=(n+GROUP-1)/GROUP;
#ifdef _OPENMP
#pragma omp parallel
#endif
    {
        if(rank) {
#ifdef _OPENMP
#pragma omp for schedule(static)
#endif
            for(int i=0;i<n*rank;i++)
                hidden[i]=reduce_float(x+(i/rank)*W,a+(i%rank)*W);
        }
#ifdef _OPENMP
#pragma omp for schedule(static)
#endif
        for(int job=0;job<H*stride;job++) {
            int k=job/stride;
            int t=(job%stride)*GROUP;
            int size=(n-t>=GROUP)?GROUP:n-t;
            float z[GROUP];
            if(size==GROUP)dot(w+k*W,half,x+t*W,GROUP,z);
            else dot(w+k*W,half,x+t*W,size,z);
            for(int i=0;i<size;i++){
                float v=z[i];
                if(rank) {
                    float r=0;
                    for(int m=0;m<rank;m++)r+=b[k*rank+m]*hidden[(t+i)*rank+m];
                    v+=r;
                }
                out[(t+i)*H+k]=v;
            }
        }
    }
    return 0;
}
