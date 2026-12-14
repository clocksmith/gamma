/* Two passes over the same 3 x 2304 x 3072 words, one scratch row.
 * The old and new masks refer to HCVD, in that order.
 * Compile without -ffast-math, contraction or reassociation. */
#include "cells.h"
#include <time.h>

#define NSITES 3
#define NROW 2304
#define FRANK 4
#define PER (FRANK*(COLS+NROW))
#define TOTAL (NSITES*NROW*COLS)

typedef struct {
    Record code;
    uint16_t source[COLS],target[COLS];
    float delta[COLS],single[COLS];
} Work;

size_t work_size(void){return sizeof(Work);}

static inline double seconds(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return (double)t.tv_sec+1e-9*(double)t.tv_nsec;
}

/* Match the frozen order exactly, including the separate rounding of
 * component products and the four per-adapter dot products. */
static inline void displacement(const float *f,unsigned site,unsigned row,
                                unsigned mask,Work *restrict w) {
    memset(w->delta,0,sizeof(w->delta));
    for(unsigned a=0;a<4;a++){
        if(!(mask&(1u<<a)))continue;
        const float *left=f+(NSITES*a+site)*PER;
        const float *right=left+COLS*FRANK+FRANK*row;
        memset(w->single,0,sizeof(w->single));
        for(unsigned j=0;j<FRANK;j++){
            const float r=right[j];
            const float *l=left+COLS*j;
            for(unsigned k=0;k<COLS;k++)w->single[k]+=r*l[k];
        }
        for(unsigned k=0;k<COLS;k++)w->delta[k]+=w->single[k];
    }
}

static inline bool next(const uint16_t *current,const float *f,unsigned site,
                        unsigned row,unsigned a,unsigned b,int ftype,Work *w) {
    if(a){
        displacement(f,site,row,a,w);
        if(!decode(current,w->delta,ftype,COLS,w->source,&w->code,NULL))return false;
    }else{
        memcpy(w->source,current,2*COLS);
    }
    if(!b){
        memcpy(w->target,w->source,2*COLS);
        return true;
    }
    displacement(f,site,row,b,w);
    return prepare(w->source,w->delta,ftype,COLS,w->target,&w->code)&&embed(w->target,&w->code);
}

/* The caller owns the buffers exclusively. Refusal codes are 1-based row
 * numbers. A negative return after a successful preflight is fatal. */
int change_all(uint16_t *current,const float *f,unsigned a,unsigned b,int ftype,double *times) {
    if(!fp_ok()||!current||!f||!times||a>15||b>15||a==b||(ftype!=HALF&&ftype!=BF))return -1;
    Work w;
    int status=0;
    for(unsigned write=0;write<2;write++){
        double start=seconds();
        for(unsigned site=0;site<NSITES;site++){
            for(unsigned row=0;row<NROW;row++){
                unsigned j=site*NROW+row;
                uint16_t *x=current+COLS*j;
                if(!next(x,f,site,row,a,b,ftype,&w)){
                    status=write?-2:(int)(1u+j);
                    goto finished;
                }
                if(write)memcpy(x,w.target,2*COLS);
            }
        }
        times[write]=seconds()-start;
    }
finished:
    /* Scratch is invalid outside this request and cannot serve later ones. */
    {
        volatile unsigned char *ptr=(volatile unsigned char *)&w;
        for(size_t i=0;i<sizeof(w);i++)ptr[i]=0;
    }
    return status;
}
