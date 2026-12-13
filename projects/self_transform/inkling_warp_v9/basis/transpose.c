// Adjoint of each packed expert matmul. Routes are fixed in a local derivative.
#include <immintrin.h>
#include <stdint.h>
#include <math.h>
void transpose(float *out, const float *dy, const int64_t *ids, const uint8_t *data,
            const uint8_t *scales, const float *fp8, const float *outer,
            int routes, int cols, int rows, int up, int fp4){
    const __m512 lut=_mm512_setr_ps(0,.5,1,1.5,2,3,4,6,0,-.5,-1,-1.5,-2,-3,-4,-6);
    float scale[256];
    for(int i=0;i<256;i++)scale[i]=fp4?fp8[i]:ldexpf(1.f,i-127);
    #pragma omp parallel for schedule(static) num_threads(6)
    for(int r=0;r<routes;r++){
        int e=ids[r];
        float *o=out+r*cols;
        for(int j=0;j<rows;j++){
            float g=dy[r*rows+j];
            if(g==0)continue;
            int idx=e*rows+j;
            __m512 grad=_mm512_set1_ps(fp4?outer[e]*g:g);
            if(fp4){
                const uint8_t *p=data+idx*(cols/2),*s=scales+idx*(cols/16);
                for(int i=0;i<cols/16;i++){
                    __m128i bytes=_mm_loadl_epi64((const __m128i*)(p+8*i));
                    __m128i v=_mm_unpacklo_epi8(bytes,_mm_srli_epi16(bytes,4));
                    __m512 q=_mm512_permutexvar_ps(_mm512_cvtepu8_epi32(v),lut);
                    __m512 w=_mm512_mul_ps(q,_mm512_set1_ps(scale[s[i]]));
                    _mm512_storeu_ps(o+i*16,_mm512_fmadd_ps(grad,w,_mm512_loadu_ps(o+i*16)));
                }
            }else{
                const uint8_t *p=data+idx*cols,*s=scales+idx*(cols/32);
                for(int i=0;i<cols;i+=16){
                    __m512 q=_mm512_i32gather_ps(_mm512_cvtepu8_epi32(_mm_loadu_si128((const __m128i*)(p+i))),fp8,4);
                    __m512 w=_mm512_mul_ps(q,_mm512_set1_ps(scale[s[i/32]]));
                    _mm512_storeu_ps(o+i,_mm512_fmadd_ps(grad,w,_mm512_loadu_ps(o+i)));
                }
            }
        }
    }
}
