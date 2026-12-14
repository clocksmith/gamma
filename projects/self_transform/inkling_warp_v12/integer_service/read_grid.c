/* Read a live signed Q16 matrix with scale 2^e per output row.
 * Same reduction order and grouping as the native two-byte comparison.
 * No FP32 matrix, temporary decoded rows, saved source or resident overlay. */
#include "../two_byte/product.c"
#include "../float_merge/recovery.h"

static inline void accumulate(const uint16_t *row,int e,const float *x,int n,float *z){
    float h=value((uint32_t)(127+e)<<23);
#ifdef __AVX512F__
    __m512 r[GROUP];
    for(int j=0;j<n;j++)r[j]=_mm512_setzero_ps();
    for(int k=0;k<W;k+=16){
        __m256i words=_mm256_loadu_si256((const __m256i*)(row+k));
        __m512 exact=_mm512_cvtepi32_ps(_mm512_cvtepi16_epi32(words));
        __m512 a=_mm512_mul_ps(exact,_mm512_set1_ps(h));
        for(int j=0;j<n;j++)r[j]=_mm512_fmadd_ps(_mm512_loadu_ps(x+j*W+k),a,r[j]);
    }
    for(int j=0;j<n;j++)z[j]=_mm512_reduce_add_ps(r[j]);
#else
    float r[GROUP][16]={{0}};
    for(int k=0;k<W;k++){
        int q=(int)row[k]-((row[k]&32768u)?65536:0);
        float a=(float)q*h;
        for(int j=0;j<n;j++)r[j][k%16]+=a*x[j*W+k];
    }
    for(int j=0;j<n;j++){
        float a=0;
        for(int k=0;k<16;k++)a+=r[j][k];
        z[j]=a;
    }
#endif
}

int grid16(const uint16_t *restrict w,const int8_t *restrict exp,int format,
           const float *restrict x,int n,int h,int d,float *restrict out){
    if(!w||!x||!out||!exp||format!=16||n<=0||n>MAX_ROWS||h!=H||d!=W||!fp_ok())return -1;
    for(int i=0;i<H;i++)if(exp[i]<-30||exp[i]>-8)return -2;
    int groups=(n+GROUP-1)/GROUP;
#ifdef _OPENMP
#pragma omp parallel for schedule(static)
#endif
    for(int i=0;i<H*groups;i++){
        float z[GROUP];
        int k=i/groups,t=(i%groups)*GROUP;
        int len=n-t>=GROUP?GROUP:n-t;
        if(len==GROUP)accumulate(w+k*W,exp[k],x+t*W,GROUP,z);
        else accumulate(w+k*W,exp[k],x+t*W,len,z);
        for(int j=0;j<len;j++)out[(t+j)*H+k]=z[j];
    }
    return 0;
}
