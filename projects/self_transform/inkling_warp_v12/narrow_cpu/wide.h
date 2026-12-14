#ifdef __AVX512F__
#include <immintrin.h>

/* Exactly 16 lanes, ordinary nearest-even conversions. Explicit products
 * in products() are compiled with contraction off in all builds. */
static inline int wide_row(uint16_t *row,Chunk *buf,int undo,Index *idx,unsigned *pos){
    Exceptions *e=&buf->extra;
    memset(e->avoid,0,WINDOW);
    e->items=0;
    __m512i one=_mm512_set1_epi32(1),mag=_mm512_set1_epi32(32767);
    for(unsigned i=0;i<COLS;i+=16){
        __m512 d=_mm512_loadu_ps(buf->d+i);
        __m256i y;
        __m512i g;
        if(undo){
            y=_mm256_loadu_si256((const __m256i *)(row+i));
            __m512 high=_mm512_cvtph_ps(y);
            __m512 raw=_mm512_mask_sub_ps(high,_mm512_cmp_ps_mask(d,_mm512_setzero_ps(),_CMP_NEQ_OQ),high,d);
            __m512i v=_mm512_castps_si512(raw);
            __m512i parity=_mm512_and_si512(one,_mm512_srli_epi32(v,16));
            g=_mm512_srli_epi32(_mm512_add_epi32(v,_mm512_add_epi32(mag,parity)),16);
            _mm256_storeu_si256((__m256i *)(buf->word+i),_mm512_cvtepi32_epi16(g));
        }else{
            g=_mm512_cvtepu16_epi32(_mm256_loadu_si256((const __m256i *)(buf->word+i)));
            __m512 x=_mm512_castsi512_ps(_mm512_slli_epi32(g,16));
            __m512 value=_mm512_mask_add_ps(x,_mm512_cmp_ps_mask(d,_mm512_setzero_ps(),_CMP_NEQ_OQ),x,d);
            y=_mm512_cvtps_ph(value,_MM_FROUND_TO_NEAREST_INT|_MM_FROUND_NO_EXC);
            _mm256_storeu_si256((__m256i *)(row+i),y);
        }
        __m512i abs_g=_mm512_and_si512(g,mag);
        __m512i exp_y=_mm512_srli_epi32(_mm512_and_si512(mag,_mm512_cvtepu16_epi32(y)),10);
        __m512i limit=_mm512_add_epi32(_mm512_max_epi32(exp_y,one),
                         _mm512_set1_epi32((!idx&&i<WINDOW)?111:110));
        __m512i pred=_mm512_srai_epi32(_mm512_sub_epi32(abs_g,one),7);
        unsigned bits_low=_mm512_cmplt_epi32_mask(pred,limit);
        bits_low|=_mm512_cmpgt_epi32_mask(abs_g,_mm512_set1_epi32(LAST));
        while(bits_low){
            unsigned j=i+(unsigned)__builtin_ctz(bits_low);
            if(!inspect(e,j,row[j],buf->d[j],buf->word+j,undo,idx!=NULL))return 0;
            bits_low&=bits_low-1u;
        }
    }
    return patch(e,row,buf->word,undo,idx,pos);
}
#define registered_row wide_row
#else
#define registered_row scalar_row
#endif
