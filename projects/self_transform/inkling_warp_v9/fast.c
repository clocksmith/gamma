// CPU screening only. Vector reductions may change floating-point association.
#include <immintrin.h>
#include <stdint.h>
#include <math.h>
void expert(float *out, const float *x, const int64_t *ids, const uint8_t *data,
            const uint8_t *scales, const float *fp8, const float *outer,
            int routes, int cols, int rows, int up, int fp4){
    const __m512 lut=_mm512_setr_ps(0,.5,1,1.5,2,3,4,6,0,-.5,-1,-1.5,-2,-3,-4,-6);
    float scale[256];
    for(int i=0;i<256;i++) scale[i]=fp4?fp8[i]:ldexpf(1.f,i-127);
    #pragma omp parallel for schedule(static) num_threads(6)
    for(int pos=0;pos<routes*rows;pos++){
        int r=pos/rows,e=ids[r],idx=e*rows+pos%rows;
        const float *in=x+(up?r/8:r)*cols;
        __m512 z=_mm512_setzero_ps();
        if(fp4){
            const uint8_t *p=data+idx*(cols/2),*s=scales+idx*(cols/16);
            for(int i=0;i<cols/16;i++){
                __m128i b=_mm_loadl_epi64((const __m128i*)(p+8*i));
                __m128i bytes=_mm_unpacklo_epi8(b,_mm_srli_epi16(b,4));
                __m512 a=_mm512_permutexvar_ps(_mm512_cvtepu8_epi32(bytes),lut);
                z=_mm512_fmadd_ps(_mm512_loadu_ps(in+i*16),_mm512_mul_ps(a,_mm512_set1_ps(scale[s[i]])),z);
            }
            out[pos]=_mm512_reduce_add_ps(z)*outer[e];
        }else{
            const uint8_t *p=data+idx*cols,*s=scales+idx*(cols/32);
            for(int i=0;i<cols;i+=16){
                __m512 a=_mm512_i32gather_ps(_mm512_cvtepu8_epi32(_mm_loadu_si128((const __m128i*)(p+i))),fp8,4);
                z=_mm512_fmadd_ps(_mm512_loadu_ps(in+i),_mm512_mul_ps(a,_mm512_set1_ps(scale[s[i/32]])),z);
            }
            out[pos]=_mm512_reduce_add_ps(z);
        }
    }
}
