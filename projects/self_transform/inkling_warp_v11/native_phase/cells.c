/* The input word is the actual 16-bit pattern of a binary16 number.
   No assumptions about whether the low bit was changed on inverse. */
#include <math.h>
#include <stdint.h>
#include <string.h>
#include "../native/promoted.h"
typedef uint16_t B;
enum {N=ALPH*2};
static inline B word(double x){
    _Float16 h=(_Float16)x;
    B b;
    memcpy(&b,&h,sizeof(b));
    return b;
}
static inline double real(B x){
    _Float16 h;
    memcpy(&h,&x,sizeof(h));
    return (double)h;
}
static inline B source(int j){
    return j<ALPH?(B)(NEG|mag(ALPH-1-j)):(B)mag(j-ALPH);
}
static inline int address(B v){
    return v&NEG?ALPH-1-number(v&32767):ALPH+number(v);
}
static inline B merge(int j,double d){return word(real(source(j))+d);}
static inline int same(B x,B y){return (x>>1)==(y>>1);}

static inline int nearest(double z){
    double v=fabs(z);
    int j=number(word(v));
    if(j>=ALPH)j=ALPH-1;
    /* The endpoints of any gap around v are enough. Break ties to even
       source index on the magnitude side, and keep the sign of zero. */
    int k=real((B)mag(j))>v?j-1:j+1;
    if(k>=0 && k<ALPH){
        double a=fabs(real((B)mag(j))-v), b=fabs(real((B)mag(k))-v);
        if(b<a||(a==b && (j&1)))j=k;
    }
    return signbit(z)?ALPH-1-j:ALPH+j;
}

static inline int find_bin(B x,double d){
    int j=nearest(real(x)-d);
    if(same(merge(j,d),x))return j;
    int lo=0,hi=N;
    int low=ordinal((B)((x&65534)|((x>>15)&1)));
    while(lo<hi){
        int k=(lo+hi)/2;
        if(ordinal(merge(k,d))<low)lo=k+1;
        else hi=k;
    }
    return lo<N&&same(merge(lo,d),x)?lo:-1;
}

int inspect_cells(int n,const B *w,const double *delta,int mode,
                  B *ordinary,B *first,B *count,B *digit,uint8_t *free_flag,B *sub,B *snap){
    if(n<1||n>3072*96||mode<0||mode>4)return -1;
    for(int i=0;i<n;i++){
        B x=w[i];
        double d=delta[i];
        if(!isfinite(d)||fabs(d)>.25||(x&32767)>=31744)return i+1;
        if(mode==2||mode==3){
            int path=0;
            B shift=word(d);
            B y=(B)(mode==2?encode_half(x,shift):decode_base(x,shift,&path));
            if(y==INVALID||(mode==3&&encode_half(y,shift)!=x))return i+1;
            ordinary[i]=y;
            continue;
        }
        int reverse=mode==1;
        if(!reverse&&!legal(x))return i+1;
        int j=reverse?find_bin(x,d):address(x);
        if(j<0)return i+1;
        B y=merge(j,d);
        if((y&32767)>=31744)return i+1;
        int solo=(j==0||!same(merge(j-1,d),y))&&(j+1==N||!same(merge(j+1,d),y));
        if(!solo&&reverse&&y!=x){
            int di=ordinal(y)<ordinal(x)?1:-1;
            do{
                j+=di;
                if(j<0||j>=N)return i+1;
                y=merge(j,d);
            }while(y!=x&&same(y,x));
            if(y!=x)return i+1;
        }
        int l=j,r=j+1;
        if(!solo){
            while(l&&merge(l-1,d)==y)l--;
            while(r<N&&merge(r,d)==y)r++;
        }
        ordinary[i]=y;
        first[i]=(B)l;
        count[i]=(B)(r-l);
        digit[i]=(B)(j-l);
        free_flag[i]=(uint8_t)solo;
        if(mode==4){
            sub[i]=word(real(y)-d);
            snap[i]=source(nearest(real(y)-d));
        }
    }
    return 0;
}
