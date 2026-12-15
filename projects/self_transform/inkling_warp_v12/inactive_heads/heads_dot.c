/* Operands are at most 16 bits in memory. Only active heads use the scale.
 * The external-index specialization leaves the BF16 values untouched. */
#include "../two_byte/product.c"
#include "../float_merge/recovery.h"

static inline void heads_acc(const uint16_t *row,int e,const float *x,int n,float *z,int use_mark){
    float h=value((uint32_t)(127+e)<<23);
#ifdef __AVX512F__
    __m512 acc[GROUP];
    for(int j=0;j<n;j++)acc[j]=_mm512_setzero_ps();
    for(int g=0;g<W;g+=384){
        for(int k=g;k<g+256;k+=16){
            __m256i words=_mm256_loadu_si256((const __m256i*)(row+k));
            __m512 f=_mm512_cvtepi32_ps(_mm512_cvtepi16_epi32(words));
            __m512 weight=_mm512_mul_ps(_mm512_set1_ps(h),f);
            for(int j=0;j<n;j++)acc[j]=_mm512_fmadd_ps(_mm512_loadu_ps(x+j*W+k),weight,acc[j]);
        }
        for(int k=g+256;k<g+384;k+=16){
            __m256i code=_mm256_loadu_si256((const __m256i*)(row+k));
            if(use_mark)code=_mm256_and_si256(code,_mm256_set1_epi16((short)0xbfff));
            __m512 weight=_mm512_castsi512_ps(_mm512_slli_epi32(_mm512_cvtepu16_epi32(code),16));
            for(int j=0;j<n;j++)acc[j]=_mm512_fmadd_ps(_mm512_loadu_ps(x+j*W+k),weight,acc[j]);
        }
    }
    for(int j=0;j<n;j++)z[j]=_mm512_reduce_add_ps(acc[j]);
#else
    float acc[GROUP][16]={{0}};
    for(int k=0;k<W;k++){
        uint16_t w=row[k];
        float v;
        if(k%384<256)v=(float)((int)w-((w&32768u)?65536:0))*h;
        else v=value(((uint32_t)w&(use_mark?0xbfffu:0xffffu))<<16);
        for(int j=0;j<n;j++)acc[j][k%16]+=x[j*W+k]*v;
    }
    for(int j=0;j<n;j++){
        float a=0;
        for(int k=0;k<16;k++)a+=acc[j][k];
        z[j]=a;
    }
#endif
}

int heads16(const uint16_t *restrict w,const int8_t *restrict exp,int mode,
            const float *restrict x,int n,int h,int d,float *restrict out){
    if(!w||!x||!out||!exp||(mode!=1&&mode!=2)||n<=0||n>MAX_ROWS||h!=H||d!=W||!fp_ok())return -1;
    for(int i=0;i<H;i++)if(exp[i]< -23||exp[i]>-8)return -2;
    int groups=(n+GROUP-1)/GROUP;
#ifdef _OPENMP
#pragma omp parallel for schedule(static)
#endif
    for(int i=0;i<H*groups;i++){
        float z[GROUP];
        int k=i/groups,t=(i%groups)*GROUP;
        int len=n-t>=GROUP?GROUP:n-t;
        if(mode==1){
            if(len==GROUP)heads_acc(w+k*W,exp[k],x+t*W,GROUP,z,0);
            else heads_acc(w+k*W,exp[k],x+t*W,len,z,0);
        }else{
            if(len==GROUP)heads_acc(w+k*W,exp[k],x+t*W,GROUP,z,1);
            else heads_acc(w+k*W,exp[k],x+t*W,len,z,1);
        }
        for(int j=0;j<len;j++)out[(t+j)*H+k]=z[j];
    }
    return 0;
}
