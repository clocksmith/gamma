/* Inference only. Add the unmerged rank-32 product at each actually selected
 * expert before gating or reducing. Registered input factors are contiguous.
 * There is no expansion, copy or mutation of the quantized expert bank. */
#include <stdint.h>
#include <stddef.h>
#include <math.h>

enum { H=2304, F=1152, R=32, E=128, ROUTES=8 };

static inline float dot(const float *x, const float *y, int n) {
    float s=0;
#ifdef _OPENMP
#pragma omp simd reduction(+:s)
#endif
    for(int k=0;k<n;k++) s+=x[k]*y[k];
    return s;
}

int add_routed(float *out,const float *in,const int64_t *ids,
               const float *a,const float *b,int ae,int be,int routes,int slot) {
    if (!out || !in || !ids || !a || !b || !routes || routes<0 ||
        routes>ROUTES*1024 || routes%ROUTES || slot<0 || slot>2 ||
        (ae!=1 && ae!=E) || (be!=1 && be!=E))return -1;
    for(int r=0;r<routes;r++) if(ids[r]<0 || ids[r]>=E)return -2;
    const int expand=slot!=2, cols=expand?H:F, rows=expand?F:H;
#ifdef _OPENMP
#pragma omp parallel for schedule(static)
#endif
    for(int r=0;r<routes;r++) {
        int e=(int)ids[r];
        const float *u=in+(expand?r/ROUTES:r)*cols;
        const float *x=a+(ae==1?0:e*R*cols);
        const float *y=b+(be==1?0:e*rows*R);
        float z[R];
        for(int j=0;j<R;j++)z[j]=dot(u,x+j*cols,cols);
        float *v=out+r*H;
        if (expand) {
            for(int j=0;j<F;j++)v[2*j+slot]+=dot(z,y+j*R,R);
        } else {
            for(int j=0;j<H;j++)v[j]+=dot(z,y+j*R,R);
        }
    }
    return 0;
}
