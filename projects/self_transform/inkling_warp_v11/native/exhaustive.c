/* Test every source and shift, with an independent full binary search. */
#include "promoted.h"
#include <assert.h>
#include <stdio.h>
#include <inttypes.h>
static int search(int r,int d){
    int neg=r<d,lo=0,hi=ALPH;
    while(lo<hi){
        int i=(lo+hi)/2, m=image(neg,i,d);
        if((neg&&m>r)||(!neg&&m<r))lo=i+1;
        else hi=i;
    }
    return (lo<ALPH&&image(neg,lo,d)==r)?mag(lo)|(neg?NEG:0):INVALID;
}
int main(void){
    int old=-31745;
    uint16_t dst[2*ALPH],inv[63488];
    uint64_t count=0, route[4]={0,0,0,0}, outside=0;
    for(int d=0;d<=HIGH_D;d++){
        old=-31745;
        for(int i=0;i<63488;i++)inv[i]=INVALID;
        for(int j=-ALPH;j<ALPH;j++){
            int x=j<0?NEG|mag(-1-j):mag(j);
            int y=encode_half(x,d),r=ordinal(y);
            assert(r>old&&r<31744&&r>=-31744);
            assert(d||y==x);
            old=r;
            inv[r+31744]=x;
            int tag=0;
            assert(decode_base(y,d,&tag)==x);
            assert(search(r,d)==x);
            assert(encode_half(x^NEG,d^NEG)==(y^NEG));
            assert(decode_base(y^NEG,d^NEG,NULL)==(x^NEG));
            route[tag]++;
            count++;
            dst[j+ALPH]=(uint16_t)y;
        }
        /* Check the complement explicitly, including gaps left by the injection. */
        for(int i=0;i<63488;i++){
            if(inv[i]==INVALID){
                assert(decode_base(code(i-31744),d,NULL)==INVALID);
                outside++;
            }
        }
        assert(fwrite(dst,sizeof(uint16_t),2*ALPH,stdout)==2*ALPH);
    }
    for(int b=0;b<=65535;b++){
        if(!legal(b))assert(encode_half(b,0)==INVALID);
        if((b&32767)>HIGH_D)assert(encode_half(0,b)==INVALID&&decode_base(0,b,NULL)==INVALID);
        if((b&32767)>=31744)assert(decode_base(b,0,NULL)==INVALID);
    }
    fprintf(stderr,"{\"source_words\":%d,\"positive_and_zero\":%"PRIu64",\"outside_checked\":%"PRIu64",\"inverse_paths\":[%"PRIu64",%"PRIu64",%"PRIu64",%"PRIu64"]}\n",
            2*ALPH,count,outside,route[0],route[1],route[2],route[3]);
    return 0;
}
