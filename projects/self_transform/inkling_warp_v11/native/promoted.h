#ifndef PROMOTED_H
#define PROMOTED_H
#include <stdint.h>

/* Units of 2^-24 make every half sum in the domain exact. Signed zero
 * occupies a separate ordinal. No dependency on hardware fp16 support. */
enum { ALPH=4352, NEG=32768, INVALID=65535, HIGH_D=0x3400 };
static inline int high_bit(uint64_t x){return 63-__builtin_clzll(x);}
static inline int64_t units_m(int a){
    return a<1024?a:((int64_t)(1024+(a&1023))<<((a>>10)-1));
}
static inline int64_t units(int b){
    return b&NEG?-units_m(b-NEG):units_m(b);
}
static inline int rounded(int64_t v){
    if(v<2048)return (int)v;
    int s=high_bit((uint64_t)v)-10;
    int q=(int)(v>>s);
    int64_t r=v-((int64_t)q<<s), h=(int64_t)1<<(s-1);
    return 1024*s+q+(r>h||(r==h&&(q&1)));
}
static inline int ordinal(int x){return x&NEG?32767-x:x;}
static inline int code(int r){return r<0?32767-r:r;}
static inline int mag(int i){
    if(i<256)return i;
    if(i<384)return (i-128)*2;
    if(i<512)return (i-256)*4;
    return (i-384)*8;
}
static inline int number(int m){
    return m<256?m:m<512?128+(m>>1):m<1024?256+(m>>2):384+(m>>3);
}
static inline int legal(int x){
    int m=x&32767;
    return m<31744&&mag(number(m))==m;
}
static inline int image(int neg,int i,int d){
    int m=mag(i);
    if(!d)return neg?-1-m:m;
    int64_t du=units_m(d);
    if(neg){
        int64_t r=du-units_m(m);
        int t=r<0?-1-rounded(-r):rounded(r);
        return t<d-1-i?t:d-1-i;
    }
    int t=rounded(du+units_m(m));
    if(t<d+i)t=d+i;
    if(i>0){
        /* The predecessor reservation is only needed at this exponent boundary. */
        int p=1+rounded(du+units_m(mag(i-1)));
        if(t<p)t=p;
    }
    return t;
}
static inline int encode_half(int x,int delta){
    const int sign=delta&NEG;
    if(!legal(x)||(delta&32767)>HIGH_D)return INVALID;
    return code(image((x^sign)&NEG,number(x&32767),delta&32767))^sign;
}
static inline int decode_base(int y,int delta,int *path){
    int sign=delta&NEG;
    int d=delta&32767;
    if(d>HIGH_D||(y&32767)>=31744)return INVALID;
    y^=sign;
    int r=ordinal(y),neg=r<d;
    int distance=neg?d-1-r:r-d;
    int64_t dif=units(y)-units_m(d);
    int guess=number(rounded(dif<0?-dif:dif));
    if(guess>distance)guess=distance;
    if(guess>=ALPH)guess=ALPH-1;
    int i=guess;
    if(image(neg,i,d)!=r){
        if(distance<ALPH&&distance!=i&&image(neg,distance,d)==r){
            if(path)*path=1;
            i=distance;
        }else if(i+1<ALPH&&image(neg,i+1,d)==r){
            if(path)*path=2;
            i++;
        }else{
            if(path)*path=3;
            int lo=0,hi=ALPH;
            while(lo<hi){
                int mid=(lo+hi)/2,fr=image(neg,mid,d);
                if(neg?fr>r:fr<r)lo=mid+1;
                else hi=mid;
            }
            if(lo>=ALPH||image(neg,lo,d)!=r)return INVALID;
            i=lo;
        }
    }
    return (mag(i)|(neg?NEG:0))^sign;
}
#endif
