#include "recovery.h"
#include <stddef.h>

/* Preflight the complete request. Scratch never contains a matrix. The Python
 * owner supplies immutable nonoverlapping buffers and excludes other writers. */
int change(float *x,const float *from,const float *to,size_t n) {
    if(!fp_ok()||!x||!from||!to||!n||n>21233664u)return -1;
    for(int write=0;write<2;write++){
        for(size_t i=0;i<n;i++){
            float base,result;
            if(!decode_source(x[i],from[i],&base)||!encode_source(base,to[i],&result))
                return write ? -2 : (int)(i+1u);
            if(write)x[i]=result;
        }
    }
    return 0;
}

/* Numerical reference for the finite-domain test. The input is immutable. */
int complete(const float *src,const float *d,float *result,size_t n) {
    if(!fp_ok()||!src||!d||!result||!n||n>21233664u)return -1;
    for(size_t i=0;i<n;i++){
        float x;
        if(!encode_source(src[i],d[i],&result[i])||!decode_source(result[i],d[i],&x)||
           bits(x)!=bits(src[i]))return (int)(i+1u);
    }
    return 0;
}

/* Used only on noncanonical or hostile inputs to the validator. */
int accepts(float y,float d) {
    float x;
    return fp_ok()&&decode_source(y,d,&x);
}
