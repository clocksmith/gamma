/* Same grouping and reduction as grid16. Sign extension uses two SIMD
 * shifts on the marked run only. Untagged rows take the original path. */
#include "../integer_service/read_grid.c"

static inline void parts(const uint16_t *w,int e,const float *x,int n,float *z,int start){
    float h=value((uint32_t)(127+e)<<23);
#ifdef __AVX512F__
    __m512 r[GROUP];
    for(int j=0;j<n;j++)r[j]=_mm512_setzero_ps();
    for(int off=0;off<W;off+=512){
        int bits=off==start;
        for(int k=off;k<off+512;k+=16){
            __m256i words=_mm256_loadu_si256((const __m256i*)(w+k));
            if(bits)words=_mm256_srai_epi16(_mm256_slli_epi16(words,1),1);
            __m512 a=_mm512_mul_ps(_mm512_cvtepi32_ps(_mm512_cvtepi16_epi32(words)),_mm512_set1_ps(h));
            for(int j=0;j<n;j++)r[j]=_mm512_fmadd_ps(_mm512_loadu_ps(x+j*W+k),a,r[j]);
        }
    }
    for(int j=0;j<n;j++)z[j]=_mm512_reduce_add_ps(r[j]);
#else
    float r[GROUP][16]={{0}};
    for(int k=0;k<W;k++){
        int q=k>=start&&k<start+512?(int)(w[k]&32767)-(w[k]&16384u?32768:0):
                       (int)w[k]-(w[k]&32768u?65536:0);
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

int folded16(const uint16_t *restrict w,const uint8_t *restrict tag,int format,
             const float *restrict x,int n,int h,int d,float *restrict out){
    if(!w||!x||!out||!tag||format!=15||n<=0||n>MAX_ROWS||h!=H||d!=W||!fp_ok())return -1;
    for(int i=0;i<H;i++)if((tag[i]>>5)>6||(tag[i]&31)>22)return -2;
    int groups=(n+GROUP-1)/GROUP;
#ifdef _OPENMP
#pragma omp parallel for schedule(static)
#endif
    for(int i=0;i<H*groups;i++){
        float z[GROUP];
        int k=i/groups,t=(i%groups)*GROUP;
        int len=n-t>=GROUP?GROUP:n-t;
        int e=(tag[k]&31)-30;
        int start=(tag[k]>>5)*512;
        if(start==W){
            if(len==GROUP)accumulate(w+k*W,e,x+t*W,GROUP,z);
            else accumulate(w+k*W,e,x+t*W,len,z);
        }else{
            if(len==GROUP)parts(w+k*W,e,x+t*W,GROUP,z,start);
            else parts(w+k*W,e,x+t*W,len,z,start);
        }
        for(int j=0;j<len;j++)out[(t+j)*H+k]=z[j];
    }
    return 0;
}
