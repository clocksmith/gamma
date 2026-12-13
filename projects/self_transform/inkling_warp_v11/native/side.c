#include "displacements.c"

/* Give the ordinary sum the same source information.  A source index j grows
 * across -0,+0. All input records in this experiment use nonzero d. */
static inline int src(int j){
    return j<ALPH?(NEG|mag(ALPH-1-j)):mag(j-ALPH);
}
static inline int index_of(int b){
    return b&NEG?ALPH-1-number(b&32767):ALPH+number(b);
}
static inline int closest(double v){
    double u=fabs(v);
    int i=number(bits((_Float16)u));
    if(i>=ALPH)i=ALPH-1;
    if(i>0&&fabs(val(mag(i-1))-u)<fabs(val(mag(i))-u))i--;
    if(i+1<ALPH&&fabs(val(mag(i+1))-u)<fabs(val(mag(i))-u))i++;
    return signbit(v)?ALPH-1-i:ALPH+i;
}
static inline int ord_merge(int j,double d){
    return bits((_Float16)(val(src(j))+d));
}
/* The compatible set is contiguous since rounding is monotone. */
static int run_of(int y,double d,int *start,int *snap){
    int j=*snap=closest(val(y)-d);
    if(ord_merge(j,d)!=y){
        int lo=0,hi=2*ALPH;
        while(lo<hi){
            int mid=(lo+hi)/2;
            if(ordinal(ord_merge(mid,d))<ordinal(y))lo=mid+1;
            else hi=mid;
        }
        if(lo==2*ALPH||ord_merge(lo,d)!=y)return 0;
        j=lo;
    }
    int stop=j+1;
    while(j>0&&ord_merge(j-1,d)==y)j--;
    while(stop<2*ALPH&&ord_merge(stop,d)==y)stop++;
    *start=j;
    return stop-j;
}
/* Mode 0 measures. Mode 1 writes. Mode 2 reconstructs without writing,
 * so errors are rejected before mode 3 performs the same decode. */
int side(uint16_t *w,const float *p,int mode,unsigned char *stream,int cap,int64_t *stats){
    if(mode<0||mode>3)return 1;
    int offset=0;
    int64_t misses=0,aliases=0,maxrun=0,drift=0;
    for(int r=0;r<ROWS;r++)for(int c=0;c<WIDTH;c++){
        int i=r*WIDTH+c;
        double d=change(r,c,p);
        if(!isfinite(d)||d==0.||fabs(d)>.25)return 2;
        if(mode<2&&!legal(w[i]))return 3;
        int y=mode<2?bits((_Float16)(val(w[i])+d)):w[i];
        int first=0,snap=0,k=run_of(y,d,&first,&snap);
        if(k<1||k>2*ALPH)return 4;
        int l=k<=1?0:high_bit(k-1)+1;
        if(mode&&offset+l>cap)return 5;
        aliases+=k>1;
        if(k>maxrun)maxrun=k;
        if(mode<2){
            int z=index_of(w[i])-first;
            if(z<0||z>=k)return 6;
            misses+=src(snap)!=w[i];
            drift+=bits((_Float16)(val(y)-d))!=w[i];
            if(mode==1){
                for(int b=0;b<l;b++)stream[(offset+b)>>3]|=((z>>b)&1)<<((offset+b)&7);
                w[i]=(uint16_t)y;
            }
        }else{
            int z=0;
            for(int b=0;b<l;b++)z|=((stream[(offset+b)>>3]>>((offset+b)&7))&1)<<b;
            if(z>=k)return 7;
            if(mode==3)w[i]=(uint16_t)src(first+z);
        }
        offset+=l;
    }
    if(mode==0){
        stats[0]=offset;
        stats[1]=aliases;
        stats[2]=maxrun;
        stats[3]=misses;
        stats[4]=drift;
    }else if(offset!=cap)return 8;
    return 0;
}
