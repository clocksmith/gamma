/* All inputs have been decoded, bounded and checked under the single writer.
 * Use the same word predicate, vector conversions and SHA framing as GS12. */
#include "packed_gqa.c"

#ifdef __AVX512F__
static inline vec inc16(const int16_t *p) {
    return _mm512_cvtepi16_epi32(_mm256_loadu_si256((const __m256i *)p));
}

static inline vec plus(vec x,vec d,int sign) {
    return sign==1 ? add(x,d) : sub(x,d);
}
#endif

/* paired=1 means the two sibling heads of each triplet. paired=0 means
 * every eligible coordinate independently, including the third head. */
static inline void transfer_add(float *w,const int16_t *c,int sign,int paired) {
#ifdef __AVX512F__
    if (!paired) {
        for(int i=0;i<W;i+=16){
            vec old=_mm512_loadu_si512(w+i);
            __mmask16 eligible=65535;
            vec x=integer(old,&eligible);
            vec changed=plus(x,inc16(c+i),sign);
            _mm512_storeu_si512(w+i,shifted(old,changed,eligible));
        }
    } else {
        for(int g=0;g<W;g+=384) for(int u=0;u<128;u+=16){
            int k=g+u,r=k+128;
            vec a=_mm512_loadu_si512(w+k),b=_mm512_loadu_si512(w+r);
            __mmask16 valid=65535;
            vec x=integer(a,&valid);
            vec y=integer(b,&valid);
            x=plus(x,inc16(c+k),sign);
            y=plus(y,inc16(c+r),sign);
            _mm512_storeu_si512(w+k,shifted(a,x,valid));
            _mm512_storeu_si512(w+r,shifted(b,y,valid));
        }
    }
#else
    if (!paired) {
        for(int i=0;i<W;i++){
            int32_t x=0;
            if(read_code(w[i],&x)>0)w[i]=(float)(x+sign*c[i])*(1.f/GRID);
        }
    } else {
        for(int g=0;g<W;g+=384) for(int u=0;u<128;u++){
            int k=g+u,r=k+128;
            int32_t x=0,y=0;
            if(read_code(w[k],&x)>0 && read_code(w[r],&y)>0){
                w[k]=(float)(x+sign*c[k])*(1.f/GRID);
                w[r]=(float)(y+sign*c[r])*(1.f/GRID);
            }
        }
    }
#endif
}

/* Internal API, not a packet decoder. */
int fp_increment(float *w,int n,int count,const uint8_t *row,const int16_t *values,
                 int paired,int sign,uint8_t *digests){
    if(!w||!row||!values||!digests||n<1||n>H||n%ROWS||count<1||count>255||
       (paired!=0&&paired!=1)||(sign!=1&&sign!=-1))return -1;
    for(int j=0;j<n;j++)if(row[j]>=count)return -2;
#ifdef _OPENMP
    #pragma omp parallel for schedule(static)
#endif
    for(int j=0;j<n/ROWS;j++){
        for(int i=j*ROWS;i<(j+1)*ROWS;i++)
            transfer_add(w+i*W,values+(int)row[i]*W,sign,paired);
        hash_leaf(w+j*CHUNK,digests+j*32);
    }
    return 0;
}
