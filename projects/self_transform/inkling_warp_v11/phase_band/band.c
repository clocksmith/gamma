/* File shared by the numerical screen and a later deployment if qualified.
   An address list determined by the public observable casts, bucketed by
   magnitude with reverse address order on ties. */
#include "../phase_protect/certify.c"
#include <stddef.h>
enum { BANK=3, LABELS=604, MAXWORDS=64*3072 };
static const int redundancy[MENU]={1,6,15,28,42,56,70,80,90,100,110,125,142,166,196};

int order_words(int n,const uint16_t *y,const uint16_t *cast,uint32_t *positions){
    if(n<=0||n>MAXWORDS)return -1;
    uint32_t start[32768]={0};
    for(int i=0;i<n;i++){
        if((y[i]&32767)>=31744)return -2;
        start[cast[y[i]]&32767]++;
    }
    uint32_t sum=0;
    for(int j=0;j<32768;j++){
        uint32_t tmp=start[j];
        start[j]=sum;
        sum+=tmp;
    }
    for(int i=n-1;i>=0;i--){
        int key=cast[y[i]]&32767;
        positions[start[key]++]=(uint32_t)i;
    }
    return 0;
}

/* If r variables were each removed at degree <= 2, at most 2r
   constraints were discharged. One redundant graph vertex deletes none.
   Reject this impossible mode before building its incidence lists. */
int score_menu(int n,const uint8_t *mask,const uint8_t *tables,uint8_t *out){
    if(n<=0||n>MAXWORDS/LABELS||screen_menu(tables))return -1;
    for(int k=0;k<MENU;k++){
        int r=redundancy[k];
        const uint8_t *t=tables+k*STUB;
        int graph=(t[1]!=NONE);
        for(int j=0;j<COUNT;j++){
            if(graph&&(t[3*j+1]==NONE||t[3*j+2]!=NONE))return -2;
            for(int p=j*3;p<j*3+3 && t[p]!=NONE;p++)
                if(t[p]>=r+graph)return -3;
        }
    }
    for(int j=0;j<n;j++,mask+=LABELS){
        int banned=0;
        for(int i=0;i<LABELS;i++){
            if(mask[i]>1)return -4;
            if(i>=4)banned+=mask[i];
        }
        out[j]=0;
        for(int k=0;k<MENU;k++){
            if(2*redundancy[k]<banned)continue;
            if(can_route(tables+k*STUB,mask+4,0)){
                out[j]=(uint8_t)(k+1);
                break;
            }
        }
    }
    return 0;
}

/* Local controls. One bit per restriction in increasing service order.
   The first position in each group is spent on the mode flag. Never put
   more than 32 data bits plus the group start in a 64-bit register. */
static int observe(uint32_t banned,const uint32_t *tests,int quantity){
    for(int j=0;j<quantity;j++){
        uint32_t m=tests[j];
        if((banned&m)==m)return 0;
    }
    return 1;
}

/* bit 0 is the common phase, bit 1 is the two-shift control. All n<16
   groups occupy the same low slots with zero-extension. */
static uint8_t lut[32768],ok=0;
static uint32_t large[496];
static int bits(uint32_t z){return __builtin_popcount(z);}

int prepare_masks(const uint32_t *columns){
    for(int i=0;i<650;i++)if(columns[i]==0||columns[i]>0x7fffffffu)return -1;
    for(uint32_t x=0;x<32768;x++){
        int a=0,b=0,c=0;
        for(int j=0;j<4;j++){
            int v=bits((x>>j)&0x1111u);
            a+=v>=1;b+=v>=2;c+=v>=3;
        }
        lut[x]=(uint8_t)((bits(x)<=2)+2*(!c&&a<4&&!(a>=3&&b>=2))
          +4*observe(x&7u,columns,6)+8*observe(x&127u,columns+6,28)
          +16*observe(x,columns+34,120));
    }
    memcpy(large,columns+154,sizeof(large));
    ok=1;
    return 0;
}

/* Output: 13 cases, two per length plus successes for four quarter rules. */
int small_counts(const uint8_t *x,int n,int32_t *totals){
    if(!ok||n<0||n>MAXWORDS)return -1;
    uint64_t w[MAXWORDS/64+2]={0};
    for(int j=0;j<n;j++){
        if(x[j]>1)return -2;
        w[j/64]|=(uint64_t)x[j]<<(j%64);
    }
    for(int k=4;k<=16;k++){
        int r=0,s=0,p=0;
        unsigned max=(1u<<(k-1))-1u;
        for(int j=1;j+k-1<=n;j+=k){
            int h=j>>6,b=j&63;
            unsigned v=(unsigned)(w[h]>>b);
            if(b>65-k)v|=(unsigned)(w[h+1]<<(64-b));
            uint8_t u=lut[v&max];
            r+=u&1;s+=(u>>1)&1;
            if(k==4)p+=(u>>2)&1;
            if(k==8)p+=(u>>3)&1;
            if(k==16)p+=(u>>4)&1;
        }
        totals[2*k-8]=r;
        totals[2*k-7]=s;
        if(k==4)totals[26]=p;
        if(k==8)totals[27]=p;
        if(k==16)totals[28]=p;
    }
    int p=0;
    for(int j=1;j+31<=n;j+=32){
        uint32_t v=(uint32_t)(w[j/64]>>(j%64))&0x7fffffffu;
        p+=bits(v)<8||observe(v,large,496);
    }
    totals[29]=p;
    return 0;
}
