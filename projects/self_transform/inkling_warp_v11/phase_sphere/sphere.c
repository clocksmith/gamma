/* Fit a whole-row phase and project to an integer sphere. No global state. */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>

#define W 3072
#define T 512
#define F 1048576
#define M 65536

typedef struct {
    int16_t index[2*M], previous[2*M], held[W], check[W];
    int32_t y[W];
    uint8_t used[W];
    double cost[W], scaled[W], p[W], w[W];
} scratch;
size_t phase_workspace(void){return sizeof(scratch);}
static inline int rn(double x){return (int)floor(x+.5);}
static inline int64_t sq(int a){return (int64_t)a*a;}
static inline int ramp(int x){
    int t=abs(x);return (t<=T?0:(t>=2*T?x:2*(x-(x<0?-T:T))));
}
static inline double price(const scratch *u,int j,int step){
    return 1+step*u->cost[j]; /* change in squared distance from the optimal turn */
}
static inline int admissible(const scratch *u,int j,int step){
    int v=u->y[j]+step;
    return !u->used[j] && v>=INT16_MIN && v<=INT16_MAX;
}
static inline int change(const scratch *u,int j,int step){
    return 1+2*step*u->y[j];
}
static inline void take(scratch *u,int j,int step){
    u->used[j]=1;u->y[j]+=step;
}
static inline double entry(const scratch *u,int id){
    if(id==0)return INFINITY;
    return price(u,abs(id)-1,(id>0?1:-1));
}
static inline void keep(scratch *u,int j,int s){
    int k=M+change(u,j,s),id=(j+1)*s;
    if(entry(u,id)<entry(u,u->index[k])){
        u->previous[k]=u->index[k]; u->index[k]=(int16_t)id;
    }else if(entry(u,id)<entry(u,u->previous[k]))u->previous[k]=(int16_t)id;
}

static int two(scratch *u,int r,int exclude){
    if(!r)return 1;
    if(r&1)return 0;
    int left=0,right=0;
    double best=INFINITY;
    for(int i=0;i<W;i++)if(!u->used[i] && i!=exclude){
        for(int s=-1;s<=1;s+=2)if(admissible(u,i,s)){
            int k=M+r-change(u,i,s);
            if(k<0 || k>=2*M)continue;
            int id=u->index[k];
            if(abs(id)-1==i || abs(id)-1==exclude)id=u->previous[k];
            if(!id || abs(id)-1==i || abs(id)-1==exclude)continue;
            double v=price(u,i,s)+entry(u,id);
            if(v<best){left=(i+1)*s;right=id;best=v;}
        }
    }
    if(!left)return 0;
    take(u,abs(left)-1,left<0?-1:1);
    take(u,abs(right)-1,right<0?-1:1);
    return 1;
}

/* Match two low-cost moves, or complete the odd parity with a third. */
static int finish(scratch *u,int r){
    if(!r)return 1;
    memset(u->index,0,sizeof u->index);
    memset(u->previous,0,sizeof u->previous);
    int best=0;
    for(int i=0;i<W;i++)if(!u->used[i]){
        for(int s=-1;s<=1;s+=2)if(admissible(u,i,s)){
            keep(u,i,s);
            if(price(u,i,s)<entry(u,best))best=(i+1)*s;
        }
    }
    if(!(r&1))return two(u,r,-1);
    if(abs(r)<M && u->index[M+r])best=u->index[M+r];
    if(best){
        int j=abs(best)-1,s=best<0?-1:1;
        if(two(u,r-change(u,j,s),j)){take(u,j,s);return 1;}
    }
    int attempts=0;
    for(int i=0;i<W&&attempts<40;i++)if(!u->used[i])
        for(int s=-1;s<=1;s+=2)if(admissible(u,i,s)){
            if(two(u,r-change(u,i,s),i)){take(u,i,s);return 1;}
            ++attempts;
        }
    return 0;
}

static int repair(scratch *u,const int16_t *q,int64_t r){
    if(!r)return 1;
    for(int j=0;j<W;j++){
        u->used[j]=abs((int)q[j])<2*T;
        u->cost[j]=2*(u->y[j]-u->p[j]);
    }
    for(int loop=0;loop<W;loop++){
        if(llabs(r)<18000 && finish(u,(int)r))return 1;
        int k=-1,best=0;
        double penalty=INFINITY;
        for(int i=0;i<W;i++)if(!u->used[i]){
            int s=((r>0)==(u->y[i]>=0))?1:-1;
            if(!admissible(u,i,s))continue;
            int change_i=change(u,i,s);
            if((change_i>0)!=(r>0) || llabs(r-change_i)>llabs(r)+6000)continue;
            double x=(price(u,i,s)+.02)/abs(change_i);
            if(x<penalty){k=i;best=s;penalty=x;}
        }
        if(k<0)return 0;
        r-=change(u,k,best);
        take(u,k,best);
    }
    return !r;
}

/* Predict a Q16 code from the nearest original BF16 bins. Test full
 * decoder equality, rather than assuming a sufficient bin separation. */
static inline int snap(double x,float scale){
    float h=(float)(fabs(x)*scale);
    uint32_t bits;
    memcpy(&bits,&h,sizeof bits);
    int b=(int)(bits>>16),sign=x<0?-1:1;
    int chosen=0;
    double best=INFINITY;
    for(int k=b-1;k<=b+2;k++)if(k>0 && k<0x7f80){
        bits=(uint32_t)k<<16;
        memcpy(&h,&bits,sizeof h);
        float r=(sign*h)/scale;
        if(fabsf(r)>16384.5f)continue;
        int candidate=(int)floorf(r+.5f);
        double a=fabs(candidate-x);
        if(a<best){best=a;chosen=candidate;}
    }
    return chosen;
}
static int decode(scratch *u,const int16_t *y,const int64_t *d,float scale,int16_t *q){
    int64_t target=0;
    int big=0;
    for(int j=0;j<W;j++){
        double v=d[j]/(double)F;
        int m=y[j]-rn(v);
        target+=sq(y[j]);
        if(abs(m)<=T){q[j]=(int16_t)m;target-=sq(m);u->w[j]=0;}
        else {u->w[j]=y[j]-v;big++;}
    }
    if(!big)return target==0;
    if(target<=0)return 0;
    double a=0;
    for(int it=0;it<14;it++){
        double u1=1/(1+a),u2=1/(1+2*a),x=0,g=0;
        for(int j=0;j<W;j++)if(u->w[j]){
            double b=fabs(u->w[j]);
            if(b>=2*T*(1+a)){
                b*=u1; x+=b*b;g+=b*b*u1;
            }else{
                b=(b+2*T*a)*u2;x+=b*b;g+=2*(b-T)*b*u2;
            }
        }
        if(!(g>0))return 0;
        double h=(x-target)/(2*g);
        if(fabs(h)<1e-11)break;
        a+=h;
        if(!(a>-.45 && a<4))return 0;
    }
    for(int j=0;j<W;j++)if(u->w[j]){
        double b=fabs(u->w[j]);
        b=b>=2*T*(1+a)?b/(1+a):(b+2*T*a)/(1+2*a);
        if(!(b>=0 && b<=1e5))return 0;
        q[j]=(int16_t)snap(copysign(b,u->w[j]),scale);
    }
    return 1;
}

/* Mode 0 integer addition, 1 independent rounding of the ideal phase,
 * 2 same plus exact energy repair, 3 constrained coding, 4 inverse. */
static int one(scratch *u,const int16_t *q,const int64_t *d,float scale,int mode,
               int16_t *dst,int *moves,int *errors){
    if(!isfinite(scale) || scale<=1e-28f || scale>=1e16f)return 1;
    for(int j=0;j<W;j++)if(d[j]<-(int64_t)65536*F || d[j]>(int64_t)65536*F)return 2;
    int64_t length=0,after=0;
    for(int j=0;j<W;j++)length+=sq(q[j]);
    if(mode==4){
        if(!decode(u,q,d,scale,dst))return 3;
        for(int j=0;j<W;j++)after+=sq(dst[j]);
        return length==after?0:4;
    }
    double vv=0,gg=0,b=0,c=0;
    for(int j=0;j<W;j++){
        double inc=d[j]/(double)F,v=q[j]+inc;
        vv+=v*v;
        int g=ramp(q[j]);
        double h=g?v:q[j]+rn(inc);
        gg+=sq(g);b+=h*g;c+=h*h;
        u->scaled[j]=h;
    }
    if(!(vv>0 && length>0))return 5;
    double t=sqrt(length/vv),a=0;
    if(mode==3){
        c-=length;
        double delta=b*b-gg*c;
        if(c && (!(delta>=0)||b<=0))return 6;
        if(c)a=-c/(b+sqrt(delta));
        if(!(a>-.45 && a<4))return 7;
    }
    for(int j=0;j<W;j++){
        double v=q[j]+d[j]/(double)F;
        u->p[j]=t*v;
        int value=rn(mode==3?u->scaled[j]+a*ramp(q[j]):(mode==0?v:u->p[j]));
        if(value<INT16_MIN || value>INT16_MAX)return 8;
        u->y[j]=value;u->held[j]=(int16_t)value;after+=sq(value);
    }
    if(mode>=2 && !repair(u,q,length-after))return 9;
    after=0;
    for(int j=0;j<W;j++){
        after+=sq(u->y[j]);
        dst[j]=(int16_t)u->y[j];
        *moves+=u->held[j]!=u->y[j];
    }
    if(mode>=2 && after!=length)return 10;
    if(mode==0)return 0;
    if(!decode(u,dst,d,scale,u->check))return 11;
    for(int j=0;j<W;j++)*errors+=q[j]!=u->check[j];
    return (*errors && mode==3)?12:0;
}
/* Dry transformations. The caller owns preflight, lifetime and digest locks. */
int turn(int n,int mode,const int16_t *q,const int64_t *d,const float *s,
         int16_t *out,int *receipt){
    if(n<1||n>128||mode<0||mode>4 || q==out)return 1;
    scratch *u=malloc(sizeof *u);
    if(!u)return 2;
    for(int i=0;i<n;i++){
        int *z=receipt+i*3;
        z[1]=z[2]=0;
        z[0]=one(u,q+i*W,d+i*W,s[i],mode,out+i*W,z+1,z+2);
    }
    free(u);return 0;
}
