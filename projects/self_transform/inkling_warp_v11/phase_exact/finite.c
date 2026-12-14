/* Exhaustive finite-angle optimization with an integer necessary condition. */
#include <stdint.h>
#include <limits.h>
#include <math.h>
#include <stddef.h>

enum { Q=16384 };
typedef int64_t I;
typedef struct { int x,y; } point;
typedef struct { I error; int word,rights; } best;
typedef struct { I a,b,c; } poly;

static inline I square(I x){return x*x;}
static inline I dist(point p,point w){return square(p.x-w.x)+square(p.y-w.y);}
static inline int accepted(int x){return x>=-32768 && x<=32767;}
static inline int clipped(I k){return k < -Q ? -Q : k>Q ? Q : (int)k;}
static inline I ceilroot(I x){
    I r=(I)sqrt((double)x);
    while(square(r)<x)++r;
    while(r>0 && square(r-1)>=x)--r;
    return r;
}
static inline int signed_nearest(int a){
    return a<0 ? -((-a+8192)>>14) : (a+8192)>>14;
}
static inline point quarter(point p,int i){
    switch(i){
        case 0: return p;
        case 1: return (point){-p.y,p.x};
        case 2: return (point){-p.x,-p.y};
        default:return (point){p.y,-p.x};
    }
}
static inline I polynomial(poly c,int k){return (c.a*k+c.b)*k+c.c;}
static inline int turn(point p,int j,int b,point *v){
    int x=p.x-signed_nearest(j*p.y);
    if(!accepted(x))return 0;
    int y=p.y+signed_nearest(b*x);
    if(!accepted(y)) return 0;
    x-=signed_nearest(j*y);
    if(!accepted(x))return 0;
    v->x=x;
    v->y=y;
    return 1;
}
static inline void visit(point p,point w,int j,int b,int r,best *z){
    point out;
    if(!turn(p,j,b,&out))return;
    /* The post-rotation is safe since length <= sqrt(2) Q + 25/8. */
    I d=dist(out,w);
    if (d<z->error)*z=(best){d,j,r};
}
static inline I allowance(I error){
    /* To improve on E, squared error has to be at most E-1. */
    I v=error-1;
    return v+(25*ceilroot(v)+3)/4+10;
}

static void scan(point p,point w,int rights,const int16_t *sine,best *z,uint64_t *counter){
    if(!z->error)return;
    const I d=dist(p,w), f=square(p.x+w.x)+square(p.y+w.y);
    const I h=2*((I)p.y*w.x-(I)p.x*w.y);
    I e=allowance(z->error);
    poly c={f-e,2*Q*h,(d-e)*Q*Q};
    int lo=-Q,hi=Q;
    if(c.a<=0){
        /* The minimum is at an endpoint. A rare nonempty case is searched in full. */
        if(polynomial(c,-Q)>0 && polynomial(c,Q)>0)return;
    }else{
        int mid=clipped(-Q*h/c.a);
        if(mid>-Q && polynomial(c,mid-1)<polynomial(c,mid))--mid;
        if(mid<Q  && polynomial(c,mid+1)<polynomial(c,mid))++mid;
        if(polynomial(c,mid)>0)return;
        visit(p,w,mid,sine[mid],rights,z);
        ++*counter;
        if(!z->error)return;
        /* c is not tightened after a successful visit, so the interval can only be too large. */
        int left=mid,right=mid;
        while(lo<left){
            int k=lo+(left-lo)/2;
            if(polynomial(c,k)<=0)left=k;
            else lo=k+1;
        }
        while(right<hi){
            int k=right+(hi-right+1)/2;
            if(polynomial(c,k)<=0)right=k;
            else hi=k-1;
        }
    }
    for(int j=lo;j<=hi;++j){
        visit(p,w,j,sine[j],rights,z);
        ++*counter;
        if(!z->error)break;
    }
}

static void precompute(int16_t *sine){
    for(I j=0;j<=Q;++j){
        I denom=(I)Q*Q+j*j;
        I b=(2*j*Q*Q+denom/2)/denom;
        sine[j]=(int16_t)b;
        sine[-j]=(int16_t)-b;
    }
}

/* Error columns are per row. Tangents and right angles are scratch witnesses. */
int solve_cells(int rows,int width,const int16_t *q,const int16_t *target,
                int16_t *plain,int16_t *broad,uint8_t *nibbles,
                int64_t *errors,uint64_t *visits){
    if(rows<=0 || rows>2304 || width<=0 || width>3072 || width%4)return -1;
    int16_t buffer[2*Q+1],*sine=buffer+Q;
    precompute(sine);
    uint64_t counts[2]={0,0};
    for (int row=0;row<rows;++row){
        I e0=0,e1=0;
        for(int i=row*width/2;i<(row+1)*width/2;++i){
            point p={q[2*i],q[2*i+1]},w={target[2*i],target[2*i+1]};
            if(p.x>Q || p.x< -Q || p.y>Q || p.y< -Q)return -2;
            best z={dist(p,w),0,0};
            if((p.x||p.y) && z.error)scan(p,w,0,sine,&z,&counts[0]);
            plain[i]=(int16_t)z.word;
            e0+=z.error;
            if((p.x||p.y)&&z.error){
                /* Simultaneous negation gives identical distances except at the int16 edge. */
                int rot=((p.x==Q || p.x==-Q) && (p.y==Q || p.y==-Q)) ? 4 : 2;
                for(int r=1;r<4*rot && z.error;++r){
                    point a=quarter(p,r>>2);
                    point b=quarter(w,(4-(r&3))&3);
                    scan(a,b,r,sine,&z,&counts[1]);
                }
            }
            broad[i]=(int16_t)z.word;
            if((i&1)==0)nibbles[i/2]=(uint8_t)z.rights;
            else nibbles[i/2]|=(uint8_t)(z.rights<<4);
            e1+=z.error;
        }
        errors[2*row]=e0;
        errors[2*row+1]=e1;
    }
    visits[0]=counts[0];visits[1]=counts[1];
    return 0;
}

/* A writer gets no direct target, error records, optimizer or original grid. */
int execute(int count,int16_t *data,const int16_t *words,const uint8_t *nibbles,
            int broad,int direction,int commit){
    if(count<=0 || count>2304*1536 || count%2 || (direction!=1 && direction!=-1)
       || (commit!=0 && commit!=1) || (broad!=0 && broad!=1))return -1;
    int16_t buffer[2*Q+1],*sine=buffer+Q;
    precompute(sine);
    for(int i=0;i<count;++i){
        int j=direction*words[i];
        if(j< -Q || j>Q)return -2;
        int r=broad ? ((nibbles[i/2]>>(4*(i&1)))&15) : 0;
        int first=r>>2,last=r&3;
        if(direction<0){
            int temp=first;
            first=(4-last)&3;
            last=(4-temp)&3;
        }
        point p={data[2*i],data[2*i+1]},v;
        p=quarter(p,first);
        if(!accepted(p.x)||!accepted(p.y)||!turn(p,j,sine[j],&v))return -3;
        p=quarter(v,last);
        if(!accepted(p.x)||!accepted(p.y))return -4;
        if(commit){data[2*i]=(int16_t)p.x;data[2*i+1]=(int16_t)p.y;}
    }
    return 0;
}
