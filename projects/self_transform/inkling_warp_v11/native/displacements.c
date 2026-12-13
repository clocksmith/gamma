#include <string.h>
#include <math.h>
#include "promoted.h"

enum { ROWS = 2304, WIDTH = 3072, R = 4, FACTORS = (ROWS+WIDTH)*R };
static inline uint16_t bits(_Float16 v){
    uint16_t u; memcpy(&u,&v,2); return u;
}
static inline double val(uint16_t b){return (double)units(b)*0x1p-24;}
static inline double change(int y,int x,const float *p){
    double d=0;
    for(int k=0;k<R;k++)d+=(double)p[k*WIDTH+x]*(double)p[R*WIDTH+y*R+k];
    return d;
}
int convert(uint16_t *w){
    for(int i=0;i<ROWS*WIDTH;i++){
        uint32_t b=(uint32_t)w[i]<<16;
        float x;
        memcpy(&x,&b,4);
        uint16_t f=bits((_Float16)x);
        if(!legal(f))return 1;
        w[i]=f;
    }
    return 0;
}
/* Work only on a row at a time. The metric never supplies data to either write. */
enum {
    TOTAL, ZERO, TINY, NORM2, ERRFP, ERRQ, ERRMAP, ERRBASE, ERRQABS,
    DISTURBED, SHIFTED, DIFFERENT, MAXCHANGE, EQUAL_D, ERR_TINY, ERR_OTHER,
    TRAVELLED, RMS2, FP_NZ, Q_NZ, SIZE
};
int compare(uint16_t *w,const float *p,double *a){
    for(int i=0;i<SIZE;i++)a[i]=0;
    for(int r=0;r<ROWS;r++){
        double am=0;
        for(int c=0;c<WIDTH;c++)am=fmax(am,fabs(val(w[r*WIDTH+c])));
        double scale=am/16384;
        if(!isfinite(scale)||scale<=0)return 1;
        for(int c=0;c<WIDTH;c++){
            uint16_t b=w[r*WIDTH+c];
            double x=val(b);
            double d=change(r,c,p);
            if(!isfinite(d)||fabs(d)>.25)return 2;
            uint16_t u=bits((_Float16)d);
            uint16_t y=bits((_Float16)(x+d));
            uint16_t stripped=bits((_Float16)(val(y)-d));
            int m=encode_half(b,u);
            if(m==INVALID)return 3;
            int64_t q=(int64_t)floor(x/scale+.5);
            int64_t dq=(int64_t)floor(d/scale+.5);
            if(q+dq>32767||q+dq< -32768)return 4;
            const int16_t sum=(int16_t)(q+dq);
            if(sum-dq!=q)return 5;
            double e0=(val(y)-x)-d,e1=dq*scale-d,e2=(val(m)-x)-d,
                   qb=q*scale-x,qe=sum*scale-(x+d);
            a[TOTAL]++;
            a[ZERO]+=(d==0.);
            a[TINY]+=(d!=0.&&fabs(d)<0x1p-14);
            a[NORM2]+=d*d;
            a[ERRFP]+=e0*e0;
            a[ERRQ]+=e1*e1;
            a[ERRMAP]+=e2*e2;
            a[ERRBASE]+=qb*qb;
            a[ERRQABS]+=qe*qe;
            a[DISTURBED]+=(stripped!=b);
            a[SHIFTED]+=(m!=b);
            a[DIFFERENT]+=(m!=y);
            a[MAXCHANGE]=fmax(fabs(d),a[MAXCHANGE]);
            a[EQUAL_D]+=((u&32767)==0);
            a[fabs(d)<0x1p-14?ERR_TINY:ERR_OTHER]+=e2*e2;
            a[TRAVELLED]+=((m&NEG)!=(b&NEG));
            a[RMS2]+=x*x;
            a[FP_NZ]+=(y!=b);
            a[Q_NZ]+=(dq!=0);
        }
    }
    return 0;
}
/* No source, residual flags or clean tensor retained by the inverse. */
int move(uint16_t *w,const float *p,int direction){
    if(direction!=1&&direction!=-1)return 1;
    for(int write=0;write<=1;write++){
        for(int r=0;r<ROWS;r++)for(int c=0;c<WIDTH;c++){
            int i=r*WIDTH+c;
            double d=change(r,c,p);
            if(!isfinite(d)||fabs(d)>.25)return 2;
            uint16_t delta=bits((_Float16)d);
            int q=direction==1?encode_half(w[i],delta):decode_base(w[i],delta,NULL);
            if(q==INVALID)return 3;
            if(write)w[i]=(uint16_t)q;
        }
    }
    return 0;
}
