/* The finite transform. Preflight and write run on an exclusively owned site.
   The fitting-only block below can be omitted by defining RUNTIME_ONLY. */
#include "pair.c"
#include <math.h>
typedef int64_t I64;

typedef struct {
    int32_t axis, mode, step, labels, sign;
    const uint8_t *row,*pair;
    const int32_t *coeff;
} Cell;
typedef struct {int a,b,c,p,q;} Phase;

static inline void where(int axis,int j,int *x,int *y){
    int h=j>>7,d=j&127;
    if(axis<2) {
        *x=h<8?384*h+d:768*(h-8)+256+d;
        *y=h<8?384*(h^axis)+128+d:*x+384;
    }else{
        *x=(j>>6)*128+(axis==2?(j&63):2*(j&63));
        *y=*x+(axis==2?64:1);
    }
}
static inline int small(int x,int k){
    unsigned i=(((uint32_t)x+512u)>>10)&1023u;
    return nearest((I64)table[i]*(k*16));
}
static inline Phase phase(int mode,const int32_t *f){
    if(mode==REAL)return (Phase){f[0],f[1],f[2],0,0};
    int u=mode==TURN||mode==BOTH?f[0]:0;
    int bend=mode==WAVE||mode==BOTH;
    return (Phase){u,sine_coeff(u),u,bend?f[1]:0,bend?f[2]:0};
}
static inline void shear(int *x,int *y,Phase t) {
    int u=*x,v=*y;
    u-=nearest((I64)t.a*v);v+=nearest((I64)t.b*u);u-=nearest((I64)t.c*v);
    if(t.p)u+=small(v,t.p);
    if(t.q)v+=small(u,t.q);
    *x=u;*y=v;
}
static inline void inverse(int *x,int *y,Phase t) {
    int u=*x,v=*y;
    if(t.q)v-=small(u,t.q);
    if(t.p)u-=small(v,t.p);
    u+=nearest((I64)t.c*v);v-=nearest((I64)t.b*u);u+=nearest((I64)t.a*v);
    *x=u;*y=v;
}
int cells(float *w,int h,int n,const Cell *op,int commit,I64 *counts){
    if(!w||!op||!counts||h<1||h>H||n<1||n>MAX_OPS||(commit!=0&&commit!=1))return -1;
    Phase p[MAX_OPS][40];
    for(int k=0;k<n;k++){
        const Cell *t=op+k;
        int m=t->labels;
        if(!t->row||!t->pair||!t->coeff||t->axis<0||t->axis>3||t->axis!=op->axis||
           t->mode<SHIFT||t->mode>REAL||t->step<0||t->step>9||(t->sign!=1&&t->sign!=-1)||
           (m!=8&&m!=10)||(m==10&&t->mode!=SHIFT))return -2;
        for(int r=0;r<h;r++)if(t->row[r]>=4)return -3;
        for(int j=0;j<WIDTH;j++)if(t->pair[j]>=m)return -4;
        for(int z=0;z<m*4;z++){
            const int32_t *f=t->coeff+z*5;
            for(int i=0;i<5;i++){
                int b=i<3?128:2048;
                if(f[i]<-b||f[i]>=b)return -5;
            }
            if(((t->mode==SHIFT||t->mode==TURN)&&(f[1]||f[2]))||
               ((t->mode==SHIFT||t->mode==WAVE)&&f[0]))return -6;
            p[k][z]=phase(t->mode,f);
        }
    }
    I64 skip=0,bad=0,changed=0;
    for(int r=0;r<h;r++)for(int j=0;j<WIDTH;j++){
        int a,b,x=0,y=0;
        where(op->axis,j,&a,&b);a+=r*W;b+=r*W;
        int i=read_code(w[a],&x),l=read_code(w[b],&y);
        if(i<0||l<0){bad++;continue;}
        if(!i||!l){skip++;continue;}
        int ox=x,oy=y;
        for(int k=0;k<n;k++){
            const Cell *t=op+k;
            int z=t->row[r]*t->labels+t->pair[j],mul=1<<t->step;
            const int *f=t->coeff+5*z;
            int dx=f[3]*mul,dy=f[4]*mul;
            if(t->sign==1){
                shear(&x,&y,p[k][z]);x+=dx;y+=dy;
            }else{
                x-=dx;y-=dy;inverse(&x,&y,p[k][z]);
            }
            if(x<=-LIMIT||x>=LIMIT||y<=-LIMIT||y>=LIMIT){bad++;break;}
        }
        changed+=(x!=ox)+(y!=oy);
        if(commit){w[a]=(float)x/GRID;w[b]=(float)y/GRID;}
    }
    counts[0]=skip;counts[1]=bad;counts[2]=changed;
    return bad?1:0;
}

#ifndef RUNTIME_ONLY
/* Offline fit. x,y are the eligible codes in one label cell, d,e the
   unrounded target changes in grid units. Only sufficient statistics
   enter the search; each cost includes both optimal bounded shifts. */
typedef struct {int x,y;double d,e;} Point;
typedef struct {const Point *s;int n,mode,step;} Input;
typedef struct {int32_t f[5];double cost;} Probe;

static inline int offset(double sum,int n,int factor) {
    if(!n)return 0;
    double q=sum/(n*(double)factor);
    return q<-2048?-2048:(q>2047?2047:(int)round(q));
}
static Probe score(Input in,Probe q){
    double xx=0,yy=0,ss=0;
    Phase t=phase(in.mode,q.f);
    for(int j=0;j<in.n;j++){
        Point p=in.s[j];
        int x=p.x,y=p.y;
        shear(&x,&y,t);
        double a=p.d-(x-p.x),b=p.e-(y-p.y);
        xx+=a;yy+=b;ss+=a*a+b*b;
    }
    int factor=1<<in.step;
    q.f[3]=offset(xx,in.n,factor);
    q.f[4]=offset(yy,in.n,factor);
    double dx=q.f[3]*factor,dy=q.f[4]*factor;
    q.cost=ss+dx*(in.n*dx-2*xx)+dy*(in.n*dy-2*yy);
    return q;
}
static Probe optimize(Input in,Probe start){
    Probe cur=score(in,start);
    for(int span=64;span>=1;span/=2)for(int pass=0;pass<2;pass++)for(int i=0;i<3;i++){
        if((in.mode==TURN&&i>0)||(in.mode==WAVE&&i==0))continue;
        Probe seed=cur;
        for(int sign=-1;sign<=1;sign+=2){
            Probe next=seed;
            next.f[i]+=span*sign;
            if(next.f[i]<-128||next.f[i]>127)continue;
            next=score(in,next);
            if(next.cost<cur.cost)cur=next;
        }
    }
    return cur;
}
int fit_cell(const int32_t *xy,const double *de,int n,int step,int shift_only,int *out,double *loss){
    if(!xy||!de||!out||!loss||n<0||n>H*WIDTH||step<0||step>9)return -1;
    Point *points=malloc((n+1)*sizeof(Point));
    if(!points)return -2;
    for(int i=0;i<n;i++){
        Point p={xy[2*i],xy[2*i+1],de[2*i],de[2*i+1]};
        if(p.x<=-LIMIT||p.x>=LIMIT||p.y<=-LIMIT||p.y>=LIMIT||
           !isfinite(p.d)||!isfinite(p.e)||fabs(p.d)>1e7||fabs(p.e)>1e7){free(points);return -3;}
        points[i]=p;
    }
    Input data={points,n,SHIFT,step};
    Probe z={{0},0},v[5];
    v[SHIFT]=score(data,z);
    for(int m=1;m<(shift_only?1:5);m++){
        data.mode=m;
        v[m]=optimize(data,z);
        if(m==BOTH){
            Probe q=optimize(data,v[TURN].cost<=v[WAVE].cost?v[TURN]:v[WAVE]);
            if(q.cost<v[m].cost)v[m]=q;
        }
    }
    for(int i=0;i<(shift_only?1:5);i++){
        memcpy(out+i*5,v[i].f,5*sizeof(int32_t));
        loss[i]=v[i].cost;
    }
    free(points);
    return 0;
}
#endif
