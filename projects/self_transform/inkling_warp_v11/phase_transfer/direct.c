/* One request at a time, one thread. Inputs FP32. No expansion buffers.
   Native weights are gathered by original row number. E8 uses the final
   288 bytes of an installed row, or consecutive rows in a charged side array. */
#include <stdint.h>
#include <stddef.h>
#include <float.h>
#include <immintrin.h>

enum { D=2304, C=56, STEP=288, OFFSET=3168 };
typedef const unsigned char *bytes;

static inline __m256 eight(const uint16_t *v) {
    const __m128i h=_mm_loadu_si128((const __m128i *)v);
    return _mm256_castsi256_ps(_mm256_slli_epi32(_mm256_cvtepu16_epi32(h),16));
}
static inline __m512 sixteen(const uint16_t *v) {
    const __m256i h=_mm256_loadu_si256((const __m256i *)v);
    return _mm512_castsi512_ps(_mm512_slli_epi32(_mm512_cvtepu16_epi32(h),16));
}
static inline __m256 book8(const float *v,bytes k) {
    return _mm256_loadu_ps(v+(size_t)8*k[0]);
}
static inline __m512 book16(const float *v,bytes k) {
    __m512 a=_mm512_castps256_ps512(book8(v,k));
    return _mm512_insertf32x8(a,book8(v,k+1),1);
}
static inline float reduce8(__m256 x){
    const __m128 h=_mm_add_ps(_mm256_extractf128_ps(x,1),_mm256_castps256_ps128(x));
    const __m128 y=_mm_add_ps(h,_mm_movehl_ps(h,h));
    return _mm_cvtss_f32(_mm_add_ss(y,_mm_shuffle_ps(y,y,1)));
}

#define ROW(lane,reg,prefix,reducer) \
static inline float dot##lane(const float *x, const uint16_t *w,bytes code,const float *t,int mode){ \
    reg a=prefix##_setzero_ps(),b=a,c=a,d=a; \
    for(int j=0;j<D;j+=4*lane){ \
        reg p=mode?book##lane(t,code+j/8):widen##lane(w+j); \
        reg q=mode?book##lane(t,code+(j+lane)/8):widen##lane(w+j+lane); \
        reg r=mode?book##lane(t,code+(j+2*lane)/8):widen##lane(w+j+2*lane); \
        reg s=mode?book##lane(t,code+(j+3*lane)/8):widen##lane(w+j+3*lane); \
        a=prefix##_fmadd_ps(prefix##_loadu_ps(x+j),p,a); \
        b=prefix##_fmadd_ps(prefix##_loadu_ps(x+j+lane),q,b); \
        c=prefix##_fmadd_ps(prefix##_loadu_ps(x+j+2*lane),r,c); \
        d=prefix##_fmadd_ps(prefix##_loadu_ps(x+j+3*lane),s,d); \
    } \
    return reducer(prefix##_add_ps(prefix##_add_ps(a,b),prefix##_add_ps(c,d))); \
}
#define widen8 eight
#define widen16 sixteen
ROW(8,__m256,_mm256,reduce8)
ROW(16,__m512,_mm512,_mm512_reduce_add_ps)

/* These are separate entry points so that both loops specialize at compile time.
   The caller validated the code range before any commit. The direct E8 table
   includes 15 zero padding vectors so that any byte still indexes in range. */
#define LAUNCH(tag,mode,lane) \
void tag(const float *h, int n, const uint16_t *head, const uint32_t *index, \
         const float *table, bytes external, uint8_t *pred){ \
    for(int i=0;i<n;i++){ \
        float best=-FLT_MAX; uint8_t out=0; \
        for(int j=0;j<C;j++){ \
            const uint16_t *r=head+(size_t)index[j]*D; \
            bytes code=mode==2 ? external+j*STEP : (bytes)r+OFFSET; \
            const float val=dot##lane(h+(size_t)i*D,r,code,table,mode); \
            if(val>best){best=val;out=(uint8_t)j;} \
        } \
        pred[i]=out; \
    } \
}
LAUNCH(native8,0,8)
LAUNCH(native16,0,16)
LAUNCH(inside8,1,8)
LAUNCH(inside16,1,16)
LAUNCH(outside8,2,8)
LAUNCH(outside16,2,16)
