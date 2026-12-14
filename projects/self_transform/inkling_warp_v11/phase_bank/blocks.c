/* C11 finite code assignment. Lookup arrays are immutable and internally derived. */
#include "../native_library/three.c"

/* The left and right endpoints are always in the same exponent group.
   Use an exact integer for the sum of up to twelve squares in units of
   the least subnormal squared. 12 * 4^29 < 2^62. */
static inline uint64_t displacement(uint32_t dif,const B *p){
    uint64_t cost=0;
    while(dif){
        int j=__builtin_ctz(dif);
        cost+=UINT64_C(1)<<(2*bucket(p[j]));
        dif&=dif-1;
    }
    return cost;
}
static inline int choose_side(int mid,B center,int at,const B *root,const double *delta){
    if(!mid)return -1;
    return (real(root[at])+delta[at]-real(center))*(real(center+1)-real(center-1))>0?1:-1;
}
int blocks(int n,B *w,const uint32_t *where,uint8_t *data,int count,int k,int phase,int free_axis,
           int write,const double *delta,const B *source_word,const B *decode,const B *offset,const B *values){
    if(!ready||n<1||n>WIDTH||(k!=3&&k!=4&&k!=6)||count<0||count>n/(k==4?8:12))return -1;
    const int size=k==3?16:256;
    int groups=count*(k==3?2:1);
    for(int g=0;g<groups;g++,where+=2*k){
        B p[12];
        uint32_t src=0;
        for(int i=0;i<k;i++){
            unsigned r=where[2*i],s=where[2*i+1];
            if(r>=(unsigned)n||s>=(unsigned)n||r==s)return -2;
            B a=p[2*i]=w[r],b=p[2*i+1]=w[s];
            if(extent[a]<2||extent[b]!=3)return -3;
            int x=a-start_word[a],y=b-start_word[b];
            src|=(uint32_t)(phase?trit(x,y):(x&1)+2*(y&1))<<(2*i);
        }
        int shift=k==3?4*(g&1):0,idx=k==3?g/2:g;
        if(decode[src]>=size)return -4;
        if(!write){
            if(!shift)data[idx]=(uint8_t)decode[src];
            else data[idx]|=(uint8_t)(decode[src]<<4);
            continue;
        }
        unsigned target=(data[idx]>>shift)&(size-1);
        int row=phase?target:target^decode[src];
        int best=99;uint32_t move=0,goal=0;uint64_t mincost=UINT64_MAX;
        for(int h=offset[row];h<offset[row+1];h++){
            uint32_t z=values[h],mask=z;
            if(phase){
                mask=0;
                for(int i=0;i<k;i++){
                    int c=(z>>(2*i))&3,d=(src>>(2*i))&3;
                    if(c!=d)mask|=1U<<(2*i+(d==1||c==1));
                }
            }
            int m=__builtin_popcount(mask);
            if(m>best)continue;
            uint64_t cost=displacement(mask,p);
            if(m<best||cost<mincost){
                best=m;mincost=cost;move=mask;goal=phase?z:src^mask;
            }
        }
        if(best>2*k||goal>=(1U<<(2*k))||decode[goal]!=target||
           (!free_axis&&(move&(move>>1)&0x555)))return -5;
        while(move){
            int j=__builtin_ctz(move);
            int r=(int)where[j];
            B u=p[j];
            int x=u-start_word[u],step;
            if(phase&&(j&1)){
                int c=(goal>>(j-1))&3;
                int left=p[j-1]-start_word[p[j-1]];
                step=(left&1?2-c:c)-x;
            }else if(x==0)step=1;
            else step=choose_side(x==1&&extent[u]==3,u,r,source_word,delta);
            if((step!=1&&step!=-1)||x+step<0||x+step>=extent[u])return -6;
            w[r]=(B)(u+step);
            move&=move-1;
        }
    }
    return 0;
}

/* Same rank and reduction order as the earlier reference. */
int product_tile(int h,int w,int r,const float *restrict b,const float *restrict a,
                 double *restrict d,int scale){
    if(h<1||h>64||w<1||w>3072||r<1||r>32||(scale!=1&&scale!=2))return -1;
    for(int i=0;i<h;i++){
        double buf[3072];
        memset(buf,0,sizeof(double)*w);
        for(int t=0;t<r;t++){
            double value=b[i*r+t];
            for(int j=0;j<w;j++)buf[j]+=value*(double)a[t*w+j];
        }
        for(int j=0;j<w;j++)d[i*w+j]+=scale*buf[j];
    }
    return 0;
}
