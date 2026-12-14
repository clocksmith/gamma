/* Numerical codec limited to the declared binary16 projections. One CPU thread. */
#include "../native_phase/cells.c"
enum { WIDTH=3072*64 };
static B start_word[65536];
static uint8_t extent[65536];
static int ready=0;
static inline B cast(B v){
    float x=(float)real(v);
    uint32_t u;
    memcpy(&u,&x,sizeof(u));
    return (B)((u+32767u+((u>>16)&1))>>16);
}
int make_cells(B *base,B *size,B *casts){
    for(int j=0;j<65536;){
        B x=(B)j;
        int stop=j+1;
        if((x&32767)<31744)
            while(stop<65536 && ((stop^j)>>10)==0 && cast((B)stop)==cast(x))stop++;
        while(j<stop){
            int n=stop-j;
            n=n==1?1:((n==2||n==4)?2:3);
            for(int k=0;k<n;k++){
                int q=j+k;
                start_word[q]=base[q]=(B)j;
                extent[q]=(uint8_t)(size[q]=(B)n);
                casts[q]=cast((B)q);
            }
            j+=n;
        }
    }
    ready=1;
    return 0;
}
static inline int find_group(B x,double d) {
    int j=nearest(real(x)-d);
    B l=start_word[x], u=(B)(l+extent[x]-1);
    if(start_word[merge(j,d)]==l)return j;
    int lo=0,hi=N,low=ordinal(x&NEG?u:l);
    while(lo<hi){
        int k=(lo+hi)/2;
        if(ordinal(merge(k,d))<low)lo=k+1;
        else hi=k;
    }
    return lo<N && start_word[merge(lo,d)]==l?lo:-1;
}
int intervals(int n,const B *w,const double *d,int rev,B *out,B *first,B *count,B *digit){
    if(!ready||n>WIDTH||n<1)return -1;
    for(int i=0;i<n;i++){
        B x=w[i];
        double u=d[i];
        if((x&32767)>=31744||!isfinite(u)||fabs(u)>8||(!rev&&!legal(x)))return i+1;
        int j=rev?find_group(x,u):address(x);
        if(j<0||j>=N)return i+1;
        B y=merge(j,u);
        if((y&32767)>=31744)return i+1;
        B a=start_word[y];
        int lo=j,hi=j+1;
        while(lo&&start_word[merge(lo-1,u)]==a)lo--;
        while(hi<N&&start_word[merge(hi,u)]==a)hi++;
        out[i]=y;first[i]=(B)lo;count[i]=(B)(hi-lo);digit[i]=(B)(j-lo);
    }
    return 0;
}
static inline int bucket(B x) {int e=(x>>10)&31;return e?e-1:0;}
/* Reserve no side array of pairs. Sorting by the two exposed properties is invariant. */
int pairs(int n,const B *w,uint32_t *buf,uint32_t *pairs){
    if(!ready||n>WIDTH||n<1)return -1;
    int counts[2][32]={{0}},tally[2]={0},next[2][32];
    for(int i=0;i<n;i++){
        B x=w[i];
        if((x&32767)>=31744)return -2;
        if(extent[x]<2)continue;
        int k=extent[x]-2;
        counts[k][bucket(x)]++;
        tally[k]++;
    }
    int num=0;
    for(int k=0;k<2;k++)for(int e=0;e<32;e++){
        next[k][e]=num;
        num+=counts[k][e];
    }
    for(int i=0;i<n;i++){
        B x=w[i];
        if(extent[x]>1)buf[next[extent[x]-2][bucket(x)]++]=(uint32_t)i;
    }
    int a=tally[0],b=tally[1],both=a<b?a:b;
    int total=both+(b-both)/2;
    int sort[32]={0},off[32];
    for(int pass=0;pass<2;pass++){
        if(pass){
            int l=0;
            for(int k=0;k<32;k++){off[k]=l;l+=sort[k];}
        }
        for(int j=0;j<total;j++){
            int y=j<both?a+j:a+both+2*(j-both);
            uint32_t x=buf[j<both?j:y+1],v=buf[y];
            int u=bucket(w[x]),z=bucket(w[v]),bkt=u>z?u:z;
            if(!pass)sort[bkt]++;
            else{
                int k=2*off[bkt]++;
                pairs[k]=x;
                pairs[k+1]=v;
            }
        }
    }
    return total;
}
/* Each row either reads the trit or reflects it through the middle symbol. */
static inline int trit(int x,int y){return x&1?2-y:y;}
static inline int bit_choice(int u,int n,int k){
    if((u&1)==k)return u;
    if(u==0)return 1;
    return n==3&&u==1?0:u-1;
}
int assign(int n,B *w,const uint32_t *loc,uint8_t *labels,int used,int kind,int write,
           const double *delta,const B *source_word){
    if(!ready||n<1||n>WIDTH||used<0||used>n/2||kind<1||kind>3)return -1;
    for(int k=0;k<used;k++){
        uint32_t p=loc[k*2],q=loc[k*2+1];
        if(p>=(unsigned)n||q>=(unsigned)n||p==q)return -1;
        B a=w[p],b=w[q],u=start_word[a],v=start_word[b];
        int m=extent[a];
        if(m<2||extent[b]!=3)return -2;
        int x=a-u,y=b-v;
        if(!write){labels[k]=(uint8_t)(kind==3?trit(x,y):kind==2?(x&1)+2*(y&1):(y&1));continue;}
        int c=labels[k];
        if(c>=(kind==3?3:1<<kind))return -3;
        int i=x,j=y;
        if(kind==3){
            if(c!=trit(x,y)){
                if(y==1||c==1)j=x&1?2-c:c;
                else i=x==1?0:1;
            }
        } else {
            if(kind==2)i=bit_choice(x,m,c&1);
            j=bit_choice(y,3,kind==1?c:c>>1);
        }
        /* A middle position can have two valid neighbors. Choose the closer
           physical value to the unrounded request, with the first on ties. */
        if(m==3&&x==1&&i==0 && (real(source_word[p])+delta[p]-real(u+1))*(real(u+2)-real(u))>0)i=2;
        if(y==1&&j==0&&kind!=3 && (real(source_word[q])+delta[q]-real(v+1))*(real(v+2)-real(v))>0)j=2;
        if(i>=m||j>=3||i<0||j<0||(kind!=2&&i!=x&&j!=y))return -4;
        w[p]=(B)(u+i);
        w[q]=(B)(v+j);
    }
    return 0;
}
