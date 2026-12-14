/* Enumerate signed-byte phase plus two sine gains. All losses scaled by 60.
   The only relaxation is one real-valued shift per row, component and band,
   without a bound on the final destination. All integer shears are literal. */
#include "pair.c"
#include <math.h>
typedef int64_t I;
typedef __int128 L;
enum { CAP=H*6 };
typedef struct {
    int32_t base_x[CAP],base_y[CAP],goal_x[CAP],goal_y[CAP];
    int32_t ax[CAP],z[CAP],u[CAP],rx[CAP],ry[CAP],v[CAP];
    int32_t marks[H+1];
} Work;
typedef struct { I xx,xz,zz; } Gram;
static const int weight[7]={0,60,30,20,15,12,10};
static inline int lookup(int x){return table[(((uint32_t)x+512u)>>10)&1023u];}
static inline int adjust(int l,int a){return nearest((I)l*a*256);}
static inline int val(int j){return (j&1)?-(j+1)/2:j/2;}

static inline Gram centered(const int *x,const int *z,const int *mark,int h){
    I xx=0,xz=0,zz=0;
    for(int r=0;r<h;r++){
        int j=mark[r],b=mark[r+1];
        I a=0,c=0,aa=0,ac=0,cc=0;
        int w=weight[b-j];
        for(;j<b;j++){
            I p=x[j],q=z[j];
            a+=p; c+=q;
            aa+=p*p; ac+=p*q; cc+=q*q;
        }
        xx+=60*aa-w*a*a;
        xz+=60*ac-w*a*c;
        zz+=60*cc-w*c*c;
    }
    return (Gram){xx,xz,zz};
}
static inline I loss(const int *x,const int *z,int gain,const int *mark,int h){
    I total=0;
    for(int r=0;r<h;r++){
        int j=mark[r],b=mark[r+1],w=weight[b-j];
        I a=0,aa=0;
        for(;j<b;j++){
            I u=x[j]-(gain?adjust(z[j],gain):0);
            a+=u; aa+=u*u;
        }
        total+=60*aa-w*a*a;
    }
    return total;
}

static inline I up(I x){
    I k=(I)sqrt((double)x);
    while((L)k*k<x)k++;
    while(k>0 && (L)(k-1)*(k-1)>=x)k--;
    return k;
}
static inline L limit(I best,I noise){
    L z=up(best)+noise;
    return 4096*z*z;
}
static inline L ideal(Gram g,int p){
    return (L)4096*g.xx-(L)128*p*g.xz+(L)p*p*g.zz;
}
static void cols(int k,int d,int axis,int *x,int *y){
    int q=384*k;
    if(axis==0||axis==1){
        *x=q+d;*y=384*(k^axis)+128+d;
    }else{
        int first=q+(d/64)*128;
        int j=d%64;
        *x=first+(axis==2?j:j*2);
        *y=*x+(axis==2?64:1);
    }
}

/* See PROOF.md. The accepted input bounds imply all residuals below
   2,600,000 codes and at most 13824 coordinates on either side. */
int cover(const float *live,const int32_t *delta,int h,int layout,int band,int radius,int prune,I *out){
    if(!live||!delta||!out||h<=0||h>H||layout<0||layout>3||band<0||band>=192||
       radius<0||radius>128||(prune!=0&&prune!=1))return -1;
    Work *w=(Work*)malloc(sizeof(Work));
    if(!w)return -2;
    int n=0,skipped=0;
    I energy=0;
    int grp=band/24,i=band%24;
    w->marks[0]=0;
    for(int r=0;r<h;r++){
        for(int d=(128*i+23)/24;d<(128*(i+1)+23)/24;d++){
            int a,b,x=0,y=0;
            cols(grp,d,layout,&a,&b);
            a+=r*W;b+=r*W;
            int m=read_code(live[a],&x),q=read_code(live[b],&y);
            I u=delta[a],v=delta[b];
            if(m<0||q<0||abs(x)>5100000||abs(y)>5100000||u<-(1<<20)||v<-(1<<20)||
               u>(1<<20)||v>(1<<20)){free(w);return -3;}
            if(!m||!q){skipped++;continue;}
            w->base_x[n]=x;w->base_y[n]=y;
            w->goal_x[n]=x+u;w->goal_y[n]=y+v;
            w->rx[n]=(int)u;w->ry[n]=(int)v;
            energy+=u*u+v*v;
            n++;
        }
        w->marks[r+1]=n;
    }
    int side=radius==128?256:(2*radius+1);
    I best=loss(w->rx,NULL,0,w->marks,h)+loss(w->ry,NULL,0,w->marks,h);
    I init=best,noise=up(15*n);
    I np=0,nq=0;
    int kt=0,kp=0,kq=0;
    for(int l=0;l<side && (!prune||best);l++){
        int t=val(l),a=t*16,b=sine_coeff(a);
        for(int j=0;j<n;j++){
            int x=w->base_x[j],y=w->base_y[j];
            x-=nearest((I)a*y);y+=nearest((I)b*x);x-=nearest((I)a*y);
            w->ax[j]=x;
            w->rx[j]=w->goal_x[j]-x;
            w->ry[j]=w->goal_y[j]-y;
            w->z[j]=lookup(y);
        }
        Gram gx=centered(w->rx,w->z,w->marks,h);
        L threshold=limit(best,noise);
        for(int ip=0;ip<side;ip++){
            int p=val(ip);
            if(prune && ideal(gx,p)>=threshold)continue;
            np++;
            I partial=loss(w->rx,w->z,p,w->marks,h);
            if(prune && partial>=best)continue;
            for(int j=0;j<n;j++)w->v[j]=lookup(w->ax[j]+adjust(w->z[j],p));
            Gram gy=centered(w->ry,w->v,w->marks,h);
            L tail=limit(prune?best-partial:best,noise);
            for(int iq=0;iq<side;iq++){
                int q=val(iq);
                if(prune && ideal(gy,q)>=tail)continue;
                nq++;
                I second=loss(w->ry,w->v,q,w->marks,h);
                if(partial<best && second<best-partial){
                    best=partial+second;kt=t;kp=p;kq=q;
                    threshold=limit(best,noise);
                    tail=limit(best-partial,noise);
                }
            }
        }
    }
    out[0]=energy;out[1]=init;out[2]=best;out[3]=kt;out[4]=kp;out[5]=kq;
    out[6]=n;out[7]=skipped;out[8]=np;out[9]=nq;
    free(w);
    return 0;
}
