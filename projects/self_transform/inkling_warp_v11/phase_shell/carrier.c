/* Lossless carrier for one admitted Inkling BF16 readout row.
   Adaptive 32-symbol order-zero arithmetic coding, 32-bit interval.
   First 2304 bytes are sign and 7 fraction bits. All unused bits are zero. */
#include <stdint.h>
#include <string.h>
#include <limits.h>

enum { W=2304, CAP=864*8, BYTES=3168 };
#define HI UINT32_C(0x80000000)
#define Q1 UINT32_C(0x40000000)
#define Q3 UINT32_C(0xc0000000)

static inline int emit(uint8_t *p,int *at,int digit){
    if(*at>=CAP)return -1;
    p[*at>>3]|=(uint8_t)(digit<<(*at&7));
    ++*at;return 0;
}
static inline int save(uint8_t *p,int *at,int digit,int *post){
    if(emit(p,at,digit))return -1;
    while(*post>0){
        if(emit(p,at,1-digit))return -1;
        --*post;
    }
    return 0;
}
static int pack_one(const uint16_t *w,uint8_t *out){
    uint32_t l=0,h=UINT32_MAX,c[33];
    uint8_t *p=out+W;
    memset(p,0,BYTES-W);
    int at=0,post=0;
    for(int j=0;j<=32;j++)c[j]=(uint32_t)j;
    for(int i=0;i<W;i++){
        unsigned t=((w[i]>>7)&255)-96u;
        if(t>=32)return -1;
        out[i]=(uint8_t)((w[i]&127)|((w[i]>>8)&128));
        uint64_t d=(uint64_t)h+1-l;
        h=l+(uint32_t)(d*c[t+1]/c[32]-1);
        l=l+(uint32_t)(d*c[t]/c[32]);
        if(l>h)return -2;
        for(;;){
            if(h<HI){
                if(save(p,&at,0,&post))return -3;
            }else if(l>=HI){
                if(save(p,&at,1,&post))return -3;
                l-=HI;h-=HI;
            }else if(l>=Q1&&h<Q3){
                ++post;l-=Q1;h-=Q1;
            }else break;
            h=(h<<1)|1u;l<<=1;
        }
        for(unsigned j=t+1;j<=32;j++)++c[j];
    }
    ++post;
    if(save(p,&at,l>=Q1,&post))return -3;
    return at;
}
static inline uint32_t bit(const uint8_t *p,int *at){
    int b=(*at)++;
    return b>=CAP?0u:(p[b>>3]>>(b&7))&1u;
}
static int unpack_one(const uint8_t *data,uint16_t *w){
    const uint8_t *p=data+W;
    uint32_t l=0,h=UINT32_MAX,c[33],v=0;
    int at=0;
    for(int j=0;j<=32;j++)c[j]=(uint32_t)j;
    for(int i=0;i<32;i++)v=(v<<1)|bit(p,&at);
    for(int i=0;i<W;i++){
        if(v<l||v>h)return -4;
        uint64_t d=(uint64_t)h+1-l;
        uint32_t sym=(uint32_t)((((uint64_t)v-l+1)*c[32]-1)/d);
        int t=0;
        while(t<32&&c[t+1]<=sym)++t;
        if(t>=32)return -5;
        w[i]=(uint16_t)(((t+96)<<7)|(data[i]&127)|((data[i]&128)<<8));
        h=l+(uint32_t)(d*c[t+1]/c[32]-1);
        l=l+(uint32_t)(d*c[t]/c[32]);
        for(;;){
            if(h<HI){
                /* low interval */
            }else if(l>=HI){
                v-=HI;l-=HI;h-=HI;
            }else if(l>=Q1&&h<Q3){
                v-=Q1;l-=Q1;h-=Q1;
            }else break;
            h=(h<<1)|1u;l<<=1;v=(v<<1)|bit(p,&at);
        }
        for(int j=t+1;j<=32;j++)++c[j];
    }
    uint8_t check[BYTES];
    int n=pack_one(w,check);
    return (n<0||memcmp(check,data,BYTES))?-6:n;
}
int row_carrier(int rows,int inverse,uint16_t *words,uint8_t *field,int32_t *sizes){
    if(rows<1||rows>4096||(inverse!=0&&inverse!=1))return -7;
    for(int i=0;i<rows;i++){
        int n=inverse?unpack_one(field+i*BYTES,words+i*W):pack_one(words+i*W,field+i*BYTES);
        sizes[i]=n;
        if(n<0)return n;
    }
    return 0;
}
