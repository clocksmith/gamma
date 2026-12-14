/* Finite DP on actual low-bit corners. Bounds are checked by the array interface. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
enum { PAIRS=1024, NS=128, R=32 };
static const uint64_t HUGE=UINT64_C(1)<<62;
static inline unsigned advance(unsigned s,unsigned k,unsigned x,unsigned g,unsigned n) {
    if(g==2)return x?s^k:s;
    unsigned out=0;
    for(unsigned j=1;j<n;j*=g)out+=((s/j+k/j*x)&3)*j;
    return out;
}
static int group(const uint8_t *key,unsigned col,unsigned i) {
    return key[(i%4)*8+(col%8)];
}
static inline unsigned best2(unsigned k,const uint8_t back[NS],const uint64_t *incoming,
        uint64_t *out,uint8_t *choice,uint64_t price0,uint64_t price1) {
    uint64_t v0=incoming[k]+price0;
    uint64_t v1=incoming[back[k]]+price1;
    choice[k]=(v1<v0);
    out[k]=(v1<v0)?v1:v0;
    return 0;
}
static int block(unsigned n,unsigned m,unsigned g,unsigned retained,
                 uint8_t back[R][4][NS],const uint8_t *key,uint8_t *phase,
                 const uint8_t *exponents,uint8_t *digits,int encode,uint8_t *trace) {
    if(!m)return 0;
    if(n<m||n>PAIRS*2)return 1;
    unsigned w=retained*g;
    if(!encode) {
        unsigned state=0;
        for(unsigned i=0;i<m;i++) {
            unsigned a=i*n/m,b=(i+1)*n/m;
            for(unsigned j=a;j<b;j++) {
                if(phase[j]>=g)return 2;
                state=advance(state,group(key,j-a,i),phase[j],g,w);
            }
            digits[i]=state%g;
            state/=g;
        }
        return 0;
    }
    uint64_t A[NS],B[NS];
    uint64_t *dp=A,*other=B;
    dp[0]=0;
    for(unsigned k=1;k<w;k++)dp[k]=HUGE;
    for(unsigned i=0;i<m;i++) {
        unsigned a=i*n/m,b=(i+1)*n/m;
        if(digits[i]>=g)return 3;
        for(unsigned j=a;j<b;j++) {
            if(phase[j]>=g||exponents[j]>23)return 4;
            uint64_t v=UINT64_C(1)<<(2*exponents[j]);
            unsigned o=phase[j];
            uint8_t (*prev)[NS]=back[(i%4)*8+((j-a)%8)];
            uint8_t *c=trace+j*w;
            if(g==2) {
                for(unsigned t=0;t<w;t++)best2(t,prev[1],dp,other,c,o?v:0,o?0:v);
            } else {
                uint64_t cost[4];
                for(unsigned q=0;q<4;q++)cost[q]=(o==q)?0:(o==(q^2)?2*v:v);
                for(unsigned t=0;t<w;t++) {
                    uint64_t p=dp[t]+cost[0];
                    int opt=0;
                    for(int l=1;l<4;l++) {
                        uint64_t d=dp[prev[l][t]]+cost[l];
                        if(d<p){opt=l;p=d;}
                    }
                    c[t]=opt;
                    other[t]=p;
                }
            }
            uint64_t *tmp=dp;dp=other;other=tmp;
        }
        /* Gather in ascending order. Source index is always at least k. */
        for(unsigned k=0;k<retained;k++)dp[k]=dp[k*g+digits[i]];
        for(unsigned k=retained;k<w;k++)dp[k]=HUGE;
    }
    unsigned s=0;
    for(unsigned k=1;k<retained;k++)if(dp[k]<dp[s])s=k;
    if(dp[s]>=HUGE)return 5;
    for(unsigned i=m;i-->0;) {
        unsigned a=i*n/m,b=(i+1)*n/m;
        s=s*g+digits[i];
        for(unsigned j=b;j-->a;) {
            unsigned col=(i%4)*8+(j-a)%8;
            phase[j]=trace[j*w+s];
            s=back[col][phase[j]][s];
        }
        if(s>=retained)return 6;
    }
    return (s!=0)?7:0;
}
int solve(unsigned n,unsigned m,unsigned g,unsigned retained,const uint8_t *key,
          uint8_t *phase,const uint8_t *exponents,uint8_t *digits,int encode) {
    if((g!=2&&g!=4)||(retained!=16&&!(retained==64&&g==2))||m>n||n>196608||!n||
        !(encode==0||encode==1))return -1;
    if(g==2&&((m|n)&1))return -2;
    uint8_t back[R][4][NS];
    unsigned w=g*retained;
    for(unsigned i=0;i<R;i++) {
        if(key[i]>=w||!(key[i]&1))return -3;
        for(unsigned x=0;x<g;x++)
            for(unsigned t=0;t<w;t++)back[i][x][advance(t,key[i],x,g,w)]=t;
    }
    unsigned step=4/g,nu=n/step,mu=m/step;
    uint8_t *trace=encode?malloc(PAIRS*step*w):NULL;
    if(encode&&!trace)return -4;
    int status=0;
    for(unsigned i=0;i<nu;i+=PAIRS) {
        unsigned last=i+PAIRS>nu?nu:i+PAIRS;
        unsigned first_symbol=(unsigned)((uint64_t)i*mu/nu);
        unsigned end_symbol=(unsigned)((uint64_t)last*mu/nu);
        status=block((last-i)*step,(end_symbol-first_symbol)*step,g,retained,
            back,key,phase+i*step,exponents+i*step,digits+first_symbol*step,encode,trace);
        if(status)break;
    }
    free(trace);
    return status;
}
