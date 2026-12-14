/* In-place deployment via one row of scratch. No side table of prior weights.
   Link with phase_shell/carrier.c. The caller holds exclusive access and checks
   the packet, row identities and the complete preflight hash before any write. */
#include <stdint.h>
#include <string.h>

int row_carrier(int,int,uint16_t *,uint8_t *,int32_t *);

enum { H=15232, W=2304, N=1152, CAP=3168, MASK=0x3fffff };
static inline uint32_t mix(uint32_t j){
    uint32_t v=j+UINT32_C(0x9e3779b9);
    v=(v^(v>>16))*UINT32_C(0x7feb352d);
    v=(v^(v>>15))*UINT32_C(0x846ca68b);
    return (v^(v>>16))&MASK;
}

static inline uint32_t read_bits(const uint8_t *data,int i,int n){
    int b=i>>3;unsigned u=data[b]|(data[b+1]<<8);
    if((i&7)+n>16)u|=data[b+2]<<16;
    return (u>>(i&7))&((1u<<n)-1);
}
static inline void write_bits(uint8_t *data,int i,int n,uint32_t u){
    int b=i>>3;u<<=(i&7);
    data[b]|=(uint8_t)u;data[b+1]|=(uint8_t)(u>>8);
    if((i&7)+n>16)data[b+2]|=(uint8_t)(u>>16);
}
static inline int pair(int mode,int rev,const uint32_t *pref,uint32_t *addr,
                       uint8_t *action,uint16_t *pair){
    uint32_t x,y,u=*addr,k=*action;
    if(!rev){
        if(mode==2){
            x=H-1-(u&2047);y=H-1-(u>>11);
        }else if(mode==3){
            x=H-1-(u&255)-((k>>1)<<8);y=((u>>8)&8191)|((u>>21)<<15);
            pair[0]=(uint16_t)(x|((k&1)<<15));pair[1]=(uint16_t)y;
            return 0;
        }else{
            int a=0,b=H;
            while(b>a+1){
                int j=(a+b)/2;
                if(pref[j]>u)b=j;
                else a=j;
            }
            x=(uint32_t)a;y=H+u-pref[b];
            if(x>=H||y>=H)return -20;
        }
        if(mode==0&&(k&1)){uint32_t t=x;x=y;y=t;}
        pair[0]=(uint16_t)(x|(((k==1)||(k==2))<<15));
        pair[1]=(uint16_t)(y|((k>>1)<<15));
    }else{
        x=pair[0]&32767;y=pair[1]&32767;
        if(x>=H||y>=H)return -21;
        if(mode==3){
            if(x<H-512||y>8191)return -22;
            *addr=((H-1-x)&255)|(y<<8)|((uint32_t)(pair[1]>>15)<<21);
            *action=(uint8_t)((pair[0]>>15)|(((H-1-x)>>8)<<1));return 0;
        }
        k=(pair[1]>>15)?((pair[0]>>15)?2u:3u):(pair[0]>>15);
        if(mode==0&&(k&1)){uint32_t t=x;x=y;y=t;}
        if(mode==2){
            if(x<H-2048||y<H-2048)return -23;
            u=H-1-x+((H-1-y)<<11);
        }else{
            if(H-y>pref[x+1]-pref[x])return -24;
            u=pref[x+1]-(H-y);
        }
        *action=(uint8_t)k;*addr=u;
    }
    return 0;
}
static inline int block(int rev,uint8_t *data,uint8_t *code,uint16_t *w,
                        const uint8_t *map,const uint16_t *sign){
    uint16_t arr[8];
    unsigned k=*code;
    if(!rev){
        for(int j=0;j<3;j++)arr[j]=(uint16_t)(H-1-read_bits(data,6*j,6));
        for(int j=0;j<5;j++){
            uint32_t z=read_bits(data,18+14*j,14);
            arr[j+3]=(uint16_t)((z&8191)|((z>>13)<<15));
        }
        for(int j=0;j<8;j++)w[j]=arr[map[8*k+j]]^sign[8*k+j];
    }else{
        unsigned mask=0,minus=0,found=0;
        for(int j=0;j<8;j++){
            unsigned m=w[j]&32767;
            if(m>=H||(m>=8192&&m<H-64))return -30;
            if(m<8192)continue;
            mask|=1u<<j;minus|=(w[j]>>15)<<found;found++;
        }
        if(found!=3)return -31;
        k=0;
        for(;k<256;k+=8){
            unsigned curr=0;
            for(int j=0;j<8;j++)if(map[8*k+j]<3)curr|=1u<<j;
            if(mask==curr)break;
        }
        if(k==256)return -32;
        k|=minus;*code=(uint8_t)k;
        for(int j=0;j<8;j++)arr[map[8*k+j]]=w[j]^sign[8*k+j];
        for(int j=0;j<3;j++)write_bits(data,6*j,6,H-1-arr[j]);
        for(int j=0;j<5;j++){
            uint16_t z=arr[j+3];
            write_bits(data,18+14*j,14,(z&8191)|((z>>15)<<13));
        }
    }
    return 0;
}
int native_row(int mode,int rev,int row,const uint16_t *src,uint16_t *dst,uint8_t *cmd,
               const uint32_t *pref,const uint8_t *map,const uint16_t *sign){
    if(mode<0||mode>4||rev<0||rev>1||row<0||row>=64||src==dst)return -9;
    uint8_t data[CAP];int32_t size;
    if(!rev){
        if(row_carrier(1,0,(uint16_t *)src,data,&size))return -10;
    }else memset(data,0,sizeof(data));
    for(int j=0;j<W/8;j++){
        uint8_t tmp[11]={0},p=rev?0:cmd[j];
        uint8_t *v=data+11*j;
        uint16_t w[8]={0};
        if(rev)memcpy(w,src+8*j,sizeof(w));
        /* One 88-bit group in little-endian bit order. */
        unsigned __int128 bits=0,mask=0;
        for(int q=0;q<4;q++)mask|=(unsigned __int128)mix((uint32_t)(N*row+4*j+q))<<(22*q);
        if(!rev){memcpy(&bits,v,11);bits^=mask;}
        if(mode==4){
            memcpy(tmp,&bits,11);
            if(block(rev,tmp,&p,w,map,sign))return -11;
            if(rev)memcpy(&bits,tmp,11);
        }else{
            for(int q=0;q<4;q++){
                uint32_t addr=(bits>>(22*q))&MASK;
                uint8_t action=(p>>(2*q))&3;
                if(pair(mode,rev,pref,&addr,&action,w+2*q))return -12;
                if(rev){
                    bits|=(unsigned __int128)addr<<(22*q);
                    p|=(uint8_t)(action<<(2*q));
                }
            }
        }
        if(rev){
            cmd[j]=p;bits^=mask;memcpy(v,&bits,11);
        }else memcpy(dst+8*j,w,sizeof(w));
    }
    if(rev&&row_carrier(1,1,dst,data,&size))return -13;
    return size;
}
