/* Bounded encoder for the explicit four-adapter format. Each destination word
   differs by at most one from its ordinary merge. A caller-supplied, immutable
   shortest-move table is built and certified once per active-set rule. */
#include "../phase_many/strides.c"
enum {BOOT=133, CELLS=171};
static inline int first_address(const B *y,const uint32_t *index,int b){
    int rank=0;
    for(int h=3;h>=0;h--){
        B a=y[index[h]];
        rank=extent[a]*rank+a-start_word[a];
    }
    return rank+(b==2?0:b==1?36:90);
}
static inline double residual_cost(const uint32_t *index,const B *z,const B *origin,
                                   const double *d,int code){
    double k=0.;
    for(int i=0;i<4;i++){
        uint32_t j=index[i];
        int move=((code>>i)&1)-((code>>(4+i))&1);
        double r=real((B)(z[j]+move))-(real(origin[j])+d[j]);
        k+=r*r;
    }
    return k;
}
int write4(int n,B *y,const uint32_t *which,const B *origin,const double *d,
           int bytes,const uint8_t *packet,const B *header_off,const uint8_t *header_moves,
           const B *body_off,const uint8_t *body_moves){
    if(!ready||n<1||n>WIDTH||bytes<BOOT||bytes>n/8)return -1;
    for(int g=0;g<bytes*2;g++){
        uint32_t idx[4];
        int binary=pack4(n,y,which+g*4,idx);
        if(binary<0)return -2;
        int j=first_address(y,idx,binary);
        int requested=packet[g/2]>>(4*(g&1))&15;
        if(j<0||j>=CELLS)return -3;
        int k=j*16+requested;
        const B *off=g<2*BOOT?header_off:body_off;
        const uint8_t *moves=g<2*BOOT?header_moves:body_moves;
        int left=off[k],right=off[k+1];
        if(right<=left||right-left>16)return -4;
        int win=moves[left];
        if(right>left+1){
            uint64_t best=UINT64_MAX;
            double err=-1.;
            for(int r=left;r<right;r++){
                int c=moves[r];
                unsigned changed=(c&15)|(c>>4);
                uint64_t ds=0;
                while(changed){
                    int pos=__builtin_ctz(changed);
                    ds+=UINT64_C(1)<<(2*bucket(y[idx[pos]]));
                    changed&=changed-1;
                }
                if(ds<best){
                    best=ds;win=c;err=-1.;
                }else if(ds==best){
                    if(err<0)err=residual_cost(idx,y,origin,d,win);
                    double e=residual_cost(idx,y,origin,d,c);
                    if(e<err){err=e;win=c;}
                }
            }
        }
        for(int i=0;i<4;i++){
            unsigned p=idx[i];
            int v=((win>>i)&1)-((win>>(4+i))&1);
            int z=(int)y[p]+v;
            if(z<0||z>65535||start_word[z]!=start_word[y[p]])return -5;
            y[p]=(B)z;
        }
    }
    return 0;
}
/* Separate reader. No original weight, mask of moves, transition or
   adapter is passed to it. The fixed launch prefix always uses parity. */
int read4(int n,const B *z,const uint32_t *which,int offset,int bytes,uint8_t *out,const uint8_t *base){
    if(!ready||n<1||n>WIDTH||offset<0||offset>n/8||bytes<0||bytes>n/8-offset)return -1;
    for(int k=0;k<2*bytes;k++){
        /* Radix product of the stable binary then ternary orders in
           an independent traversal. Within each physical pair the
           second entry must have three positions. */
        int raw[4],w[4],lim=0;
        for(int j=0;j<4;j++){
            unsigned p=which[8*offset+4*k+j];
            if(p>=(unsigned)n)return -2;
            w[j]=extent[z[p]];raw[j]=z[p]-start_word[z[p]];
            if(w[j]<2||w[j]>3||((j&1)&&w[j]!=3))return -3;
            if(w[j]==2)lim++;
        }
        int weight=1,address=0;
        for(int m=2;m<=3;m++)for(int j=0;j<4;j++)if(w[j]==m){
            address+=raw[j]*weight;
            weight*=m;
        }
        address+=lim==2?0:lim==1?36:90;
        if(address<0||address>=CELLS||base[address]>15)return -4;
        if(k&1)out[k/2]|=(uint8_t)(base[address]<<4);
        else out[k/2]=base[address];
    }
    return 0;
}
