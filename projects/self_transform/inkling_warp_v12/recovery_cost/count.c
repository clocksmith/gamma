/* Independent antecedent counting. There is no dependency on the editing code. */
#include <stdint.h>
#include <stddef.h>
#include <math.h>
#include <fenv.h>
#include <string.h>

enum { MID=0x3f81, COUNT=2*MID };
_Static_assert(sizeof(float)==4&&sizeof(_Float16)==2,"IEEE formats");

static float source(int position) {
    uint32_t w=(uint32_t)((position>=MID)?position-MID:0x8000+(MID-1-position))<<16;
    float x;
    memcpy(&x,&w,4);
    return x;
}

static uint16_t result(int i,float d,int half) {
    float x=source(i);
    float s=(d==0.0f)?x:x+d;
    uint16_t y;
    if(half){
        _Float16 h=(_Float16)s;
        memcpy(&y,&h,2);
    }else{
        uint32_t u;
        memcpy(&u,&s,4);
        u+=0x7fffu+((u>>16)&1u);
        y=(uint16_t)(u>>16);
    }
    return y;
}

/* Exponential probing from a witnessed preimage. No need for a total order on
 * the output encodings, only contiguous equality on the ordered source. */
static int reach(int i,int sign,uint16_t y,float d,int half) {
    int end=sign>0?COUNT-i:i+1;
    int lo=0,hi=1;
    while(hi<end && result(i+hi*sign,d,half)==y){
        lo=hi;hi*=2;
    }
    if(hi>end)hi=end;
    while(hi-lo>1){
        int k=lo+(hi-lo)/2;
        if(result(i+k*sign,d,half)==y)lo=k;
        else hi=k;
    }
    return lo;
}

int recount(const uint16_t *x,const float *delta,size_t n,int half,uint16_t *y,uint64_t *totals) {
    if((half!=1&&half!=0)||fegetround()!=FE_TONEAREST)return 1;
    for(size_t j=0;j<n;j++){
        unsigned mag=x[j]&0x7fff;
        float d=delta[j];
        if(mag>=MID||!(fabsf(d)<=1.f))return 2;
        int i=(x[j]&0x8000)?MID-1-(int)mag:MID+(int)mag;
        uint16_t v=result(i,d,half);
        int size=1+reach(i,1,v,d,half)+reach(i,-1,v,d,half);
        if(size<=0||size>COUNT)return 3;
        y[j]=v;
        totals[size]++;
    }
    return 0;
}
