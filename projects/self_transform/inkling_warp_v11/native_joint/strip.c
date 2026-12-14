/* Signed binary16 squares for the declared Inkling weight representation. */
#include "../native_phase/cells.c"
enum { PILOT=896, MAXSTRIP=3072*64, MAXPOWER=23 };
static inline unsigned expo(B x) {
    unsigned v=(x>>10)&31;
    return v?v-1:0;
}
static inline uint32_t bf(B v) {
    float x=(float)real(v);
    uint32_t u;
    memcpy(&u,&x,4);
    return (u+32767u+((u>>16)&1u))>>16;
}
static inline int allowed(B x) { return bf(x)==bf(x^1); }
int cast_grid(B *out) {
    for (int i=0;i<65536;i++) out[i]=(B)bf(i);
    return 0;
}
int origin(int n,const B *w,const double *delta,int rev,B *normal,B *first,B *count,B *digit) {
    if(n<=0||n>MAXSTRIP||(rev!=0&&rev!=1))return -1;
    for(int i=0;i<n;i++) {
        B x=w[i];
        double d=delta[i];
        if(!isfinite(d)||fabs(d)>.25||(x&32767)>=31744||(!rev&&!legal(x)))return i+1;
        int j=rev?find_bin(x,d):address(x);
        if(j<0)return i+1;
        B y=merge(j,d);
        if((y&32767)>=31744)return i+1;
        int wide=allowed(y);
        if(rev&&!wide&&x!=y) {
            int dir=ordinal(y)<ordinal(x)?1:-1;
            do {
                j+=dir;
                if(j<0||j>=N)return i+1;
                y=merge(j,d);
            } while (x!=y&&same(x,y));
            if(x!=y)return i+1;
        }
        B mask=wide?65534:65535;
        if(rev&&((x^y)&mask))return i+1;
        int l=j,h=j+1;
        while(l&&!((merge(l-1,d)^y)&mask))l--;
        while(h<N&&!((merge(h,d)^y)&mask))h++;
        first[i]=l; count[i]=h-l; digit[i]=j-l; normal[i]=y;
    }
    return 0;
}
int arrange(int n,const B *w,uint32_t *order) {
    if(n<=0||n>MAXSTRIP)return -1;
    int cnt[32]={0}, here[32];
    for(int i=0;i<n;i++) {
        if((w[i]&32767)>=31744||expo(w[i])>MAXPOWER)return -2;
        if(allowed(w[i]))cnt[expo(w[i])]++;
    }
    int free=0;
    for(int j=0;j<32;j++){here[j]=free; free+=cnt[j];}
    if(free<PILOT)return -3;
    for(int i=0;i<n;i++)if(allowed(w[i]))order[here[expo(w[i])]++]=i;
    int at=PILOT;
    for(int j=0;j<32;j++) {
        int start=here[j]-cnt[j];
        if(start<PILOT)start=PILOT;
        for(int k=start;k+1<here[j];k+=2) {
            order[at++]=order[k];order[at++]=order[k+1];
        }
    }
    return at;
}
