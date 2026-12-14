#include "cells.h"

typedef struct {
    uint64_t words,rows,native_fail,source_fail,conversion,idx_bits,ambiguous,
        carriers,failed_rows,biggest_cell,peak_bits,flips,accepted_words,
        side_ok,recovered;
    int64_t min_margin;
    double target_ss,render_ss,stored_ss,embedded_ss,worst_render,worst_stored,worst_embedded;
} Report;

size_t record_bytes(void){return sizeof(Record);}
size_t report_bytes(void){return sizeof(Report);}

int ranges(const uint16_t *y,const float *d,int f,size_t n,uint16_t *ans) {
    if(!fp_ok()||(f!=BF&&f!=HALF)||!n)return -1;
    for(size_t i=0;i<n;i++){
        if(!shift_word(d[i])||(y[i]&0x7fffu)>0x4000u)return -2;
        Region a=cell(y[i],d[i],f),b=exact_cell(y[i],d[i],f);
        if(a.n!=b.n||a.first!=b.first||a.donor!=b.donor)return -3;
        ans[3*i]=a.first;
        ans[3*i+1]=a.n;
        ans[3*i+2]=a.donor;
    }
    return 0;
}

/* No write on a refusal. This function is for synthetic row tests. */
int row_io(uint16_t *w,const float *d,int f,unsigned n,int inverse) {
    if(!fp_ok()||!w||!d||!n||n>COLS||(f!=BF&&f!=HALF))return -1;
    uint16_t temp[COLS];
    Record scratch;
    if(inverse){
        if(!decode(w,d,f,n,temp,&scratch,NULL))return 1;
    }else{
        if(!prepare(w,d,f,n,temp,&scratch)||!embed(temp,&scratch))return 1;
    }
    memcpy(w,temp,n*2);
    return 0;
}

static inline void error(double diff,double *ss,double *worst) {
    *ss+=diff*diff;
    if(fabs(diff)>*worst)*worst=fabs(diff);
}

static inline uint16_t conventional_roundtrip(uint16_t x,float d,int f){
    float a=expand(rounded(expand(x,BF),f),f);
    float b=expand(rounded(d,f),f);
    float y=expand(rounded(b==0.0f?a:a+b,f),f);
    uint16_t z=rounded(b==0.0f?y:y-b,f);
    return rounded(expand(z,f),BF);
}

/* Direct arithmetic audit only. Returns **candidate** words in a separate
 * measurement tile. No bytes here are part of a live serving deployment. */
int assess(const uint16_t *src,const float *offset,int f,unsigned rows,
           uint16_t *base_out,uint16_t *dest,Report *r) {
    if(!fp_ok()||!rows||rows>2304||(f!=BF&&f!=HALF))return -1;
    Record indices,scratch;
    uint16_t recovered[COLS];
    for(unsigned row=0;row<rows;row++){
        const unsigned pos=row*COLS;
        const uint16_t *x=src+pos;
        const float *d=offset+pos;
        uint16_t *y=base_out+pos,*z=dest+pos;
        if(!prepare(x,d,f,COLS,y,&indices))return 1;
        unsigned b=indices.used,c=indices.free;
        int64_t margin=(int64_t)c-(int64_t)b;
        if(!r->rows||margin<r->min_margin)r->min_margin=margin;
        r->carriers+=c;
        r->idx_bits+=b;
        r->ambiguous+=indices.entries;
        if(indices.worst>r->biggest_cell)r->biggest_cell=indices.worst;
        if(b>r->peak_bits)r->peak_bits=b;
        r->rows++;
        r->words+=COLS;
        r->failed_rows+=b>c;
        if(!decode(y,d,f,COLS,recovered,&scratch,&indices)||memcmp(x,recovered,COLS*2))return 2;
        r->side_ok+=COLS;
        memcpy(z,y,COLS*2);
        bool accept=embed(z,&indices);
        if(accept!=(b<=c))return 3;
        if(accept){
            r->accepted_words+=COLS;
            if(!decode(z,d,f,COLS,recovered,&scratch,NULL)||memcmp(x,recovered,COLS*2))return 4;
            r->recovered+=COLS;
        }
        for(unsigned j=0;j<COLS;j++){
            float w=expand(x[j],BF);
            float goal=d[j]==0.0f?w:w+d[j];
            float v=expand(y[j],f);
            r->conversion+=x[j]!=rounded(expand(rounded(w,f),f),BF);
            r->native_fail+=x[j]!=conventional_roundtrip(x[j],d[j],f);
            r->source_fail+=x[j]!=rounded(d[j]==0.0f?v:v-d[j],BF);
            r->target_ss+=((double)goal-w)*((double)goal-w);
            error((double)v-goal,&r->render_ss,&r->worst_render);
            if(accept){
                float e=expand(z[j],f);
                if((z[j]^y[j])>1u)return 5;
                r->flips+=y[j]!=z[j];
                error((double)e-goal,&r->stored_ss,&r->worst_stored);
                error((double)e-v,&r->embedded_ss,&r->worst_embedded);
            }
        }
    }
    return 0;
}
