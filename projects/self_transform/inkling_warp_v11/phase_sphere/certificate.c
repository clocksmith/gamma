/* Independent, exact objective and Lagrangian certificates.
 * Inputs have 20 fraction bits. No assumptions about the encoder. */
#include <stdint.h>
#include <math.h>

typedef __int128 wide;
#define N 3072
#define B 1048576LL
static inline wide square(int64_t a){return (wide)a*a;}
static inline int64_t closest(int64_t n,int64_t t){
    return n<0?-((-n+t/2)/t):(n+t/2)/t;
}
static int64_t multiplier(wide n,int64_t length){
    if(length==0 || n==0)return 1;
    int64_t t=(int64_t)(sqrt((double)n/length)+.5);
    return t>0?t:1;
}
static wide term(int64_t v,int q,int64_t t){
    int64_t k=closest(v,t);
    return square(k*B-v)+(t-B)*B*(square(k)-square(q));
}
/* Each returned nonnegative cost is two little endian unsigned 64-bit words. */
static int put(uint64_t *out,wide w){
    if(w<0)return 0;
    out[0]=(uint64_t)w;out[1]=(uint64_t)((unsigned __int128)w>>64);
    return 1;
}
/* row, pair, free, adapter and realized error, then actual energy shift */
int certify(int n,const int16_t *q,const int64_t *d,const int16_t *y,uint64_t *out){
    if(n<1||n>128)return 1;
    for(int i=0;i<n;i++,q+=N,d+=N,y+=N,out+=12){
        wide vv=0,rr=0,pp=0,free0=0,adapter=0,error=0;
        int64_t length=0,after=0;
        for(int j=0;j<N;j+=2){
            wide pair=0;
            int64_t before=0;
            for(int k=j;k<j+2;k++){
                if(d[k]<-65536LL*B || d[k]>65536LL*B)return 2;
                int64_t v=q[k]*B+d[k];
                pair+=square(v);
                before+=(int64_t)square(q[k]);
                after+=(int64_t)square(y[k]);
                free0+=term(v,q[k],B);
                adapter+=square(d[k]);
                error+=square(y[k]*B-v);
            }
            int64_t tp=multiplier(pair,before);
            wide h=term(q[j]*B+d[j],q[j],tp)+term(q[j+1]*B+d[j+1],q[j+1],tp);
            if(h>0)pp+=h;
            length+=before;vv+=pair;
        }
        int64_t t=multiplier(vv,length);
        for(int j=0;j<N;j++)rr+=term(q[j]*B+d[j],q[j],t);
        if(rr<free0)rr=free0;
        if(pp<rr)pp=rr;
        if(!put(out,rr)||!put(out+2,pp)||!put(out+4,free0)||!put(out+6,adapter)||!put(out+8,error))return 3;
        out[10]=(uint64_t)length;out[11]=(uint64_t)after;
    }
    return 0;
}
