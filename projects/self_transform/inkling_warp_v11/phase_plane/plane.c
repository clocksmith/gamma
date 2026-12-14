/* A plane over an entire row. One disjoint interval per entry of the axis.
   All checks precede the solve or precede reuse of their corresponding values. */
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
enum { K=16, STRIDE=192, N=K*STRIDE, H=2304, DESC=K+1 };
typedef int64_t I;

static inline I nearest(I n,I d) {
    return n>=0 ? (n+d/2)/d : -((-n+d/2)/d);
}
static inline int valid(I x) {return x>=-32768 && x<=32767;}

/* Return the first rejected (row + 1), or negative on malformed input. */
int pturn(int rows,int16_t *grid,const int32_t *delta,const uint8_t *axes,
          int fixed,int direction,int commit) {
    if(rows<1 || rows>H || (direction!=1 && direction!=-1) ||
       (commit!=1 && commit!=0) || (fixed!=0 && fixed!=1))return -1;
    I e[N], q[N], r[K];
    int p[K];
    for(int row=0;row<rows;row++){
        const uint8_t *a=axes+row*DESC;
        const int32_t *d=delta+row*N;
        int16_t *v=grid+row*N;
        if(a[K]<1 || a[K]>128)return -2;
        I m=128*(I)a[K], sum=0;
        for (int h=0;h<K;h++){
            if(a[h]>=STRIDE)return -3;
            p[h]=h*STRIDE+(fixed?0:a[h]);
            sum+=d[p[h]];
        }
        for (int i=0;i<N;i++){
            if(d[i] < -65535 || d[i]>65535)return -4;
            e[i]=(I)d[i]*K;
            q[i]=v[i];
        }
        for (int h=0;h<K;h++)e[p[h]]-=sum;
        I dot=0,den=4*K*K*K*m*m;
        for (int i=0;i<N;i++){
            dot+=q[i]*e[i];
            den+=e[i]*e[i];
        }
        I shift=direction*nearest(dot,2*K*K*m),x=0;
        for (int h=0;h<K;h++){
            q[p[h]]-=shift;
            if(!valid(q[p[h]]))return row+1;
            x+=q[p[h]];
        }
        I num=4*K*m*x, deficit=0;
        for (int h=0;h<K;h++){
            int i=p[h];
            I l=e[i]*num, f=l/den;
            if(l%den<0)--f;
            q[i]+=direction*f;
            deficit-=f;
            r[h]=l-f*den;
        }
        if(deficit<0 || deficit>=K)return -5;
        for(int j=0;j<deficit;j++){
            int best=0;
            for(int h=1;h<K;h++)if(r[h]>r[best])best=h;
            r[best]=-1;
            q[p[best]]+=direction;
        }
        I newx=0;
        dot=0;
        for (int h=0;h<K;h++){
            newx+=q[p[h]];
            for(int i=h*STRIDE;i<(h+1)*STRIDE;i++){
                if(i!=p[h])q[i]+=direction*nearest(e[i]*num,den);
                if(!valid(q[i]))return row+1;
                dot+=q[i]*e[i];
            }
        }
        if(newx!=x)return -6;
        shift=direction*nearest(dot,2*K*K*m);
        for(int h=0;h<K;h++){
            q[p[h]]-=shift;
            if(!valid(q[p[h]]))return row+1;
        }
        if(commit)for(int i=0;i<N;i++)v[i]=(int16_t)q[i];
    }
    return 0;
}
