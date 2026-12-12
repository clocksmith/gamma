// CPU inference uses one writable quantized checkpoint. Directional probes
// regenerate their inverse from the same compact parameters and seed.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
using namespace std;
constexpr int R=6,D=561,H=16,O=6,N=H*D+O*H;
struct Model { int16_t q[N]; float scale[H+O]; };
struct Atom { int8_t u[H],v[D],p[O],z[H]; };
struct Bank { Atom a[R]; };
static_assert(sizeof(Model)==18232 && sizeof(Bank)==3594);
struct Result {
    double query,proxy,chosen;
    int correct,calls,undo,outer,query_calls;
};
struct Obs { double loss; int correct; };
static uint32_t hash32(uint32_t z){
    z^=z>>16; z*=0x7feb352d; z^=z>>15; z*=0x846ca68b; return z^(z>>16);
}
static int sign(uint32_t seed,int i){return (hash32(seed+uint32_t(i))&1)?1:-1;}
template<int I,int J,int M>
static void linear(const int16_t *q,const float *s,const float *input,float *out) {
    for(int j=0;j<J;j++){
        float tmp[M]={};
        for(int i=0;i<I;i++){
            float c=float(q[I*j+i])*s[j];
            for(int k=0;k<M;k++)tmp[k]+=c*input[i*M+k];
        }
        for(int k=0;k<M;k++)out[j*M+k]=tmp[k];
    }
}
template<int M> static Obs loss(const Model &m,const float *x,const int *y) {
    float h[H*M],logit[O*M];
    linear<D,H,M>(m.q,m.scale,x,h);
    for(float &a:h)a=tanhf(a);
    linear<H,O,M>(m.q+H*D,m.scale+H,h,logit);
    double total=0;int good=0;
    for(int k=0;k<M;k++){
        int top=0;
        for(int j=1;j<O;j++)if(logit[j*M+k]>logit[top*M+k])top=j;
        double maxlog=logit[top*M+k],sum=0;
        for(int j=0;j<O;j++)sum+=exp(logit[j*M+k]-maxlog);
        total+=maxlog-logit[y[k]*M+k]+log(sum);
        good+=top==y[k];
    }
    assert(isfinite(total));
    return {total/M,good};
}
template<int M> static float norm(const int8_t (&v)[M]){
    int total=0;for(auto x:v)total+=x*x;
    assert(total>0);return sqrtf(float(total));
}
struct Dir {
    const Atom *a[R+3]{};
    float coeff[R+3]{},first[R+3]{},last[R+3]{};
    int count=0;
    void add(const Atom &v,float amount){
        int j=count++;assert(j<R+3);a[j]=&v;coeff[j]=amount;
        first[j]=amount*sqrtf(H*D)/(norm(v.u)*norm(v.v));
        last[j]=amount*sqrtf(H*O)/(norm(v.p)*norm(v.z));
    }
};
static void field(const Dir &d,int row,float *line){
    bool first=row<H; int cols=first?D:H;
    fill_n(line,cols,0.f);
    for(int k=0;k<d.count;k++){
        auto &a=*d.a[k];
        float c=first?d.first[k]*a.u[row]:d.last[k]*a.p[row-H];
        const int8_t *v=first?a.v:a.z;
        for(int i=0;i<cols;i++)line[i]+=c*v[i];
    }
}
static float peak(const Dir &d){
    float line[D],mx=0;
    for(int row=0;row<H+O;row++){
        field(d,row,line);
        for(int j=0;j<(row<H?D:H);j++)mx=max(mx,abs(line[j]));
    }
    return mx;
}
static void change(Model &m,const Dir &d,float r,int dir){
    int off=0;float line[D];
    for(int row=0;row<H+O;row++){
        field(d,row,line);
        int cols=row<H?D:H;
        for(int j=0;j<cols;j++){
            int delta=int(nearbyintf(line[j]*r));
            int value=int(m.q[off+j])+dir*delta;
            assert(value>=-32768 && value<=32767);
            m.q[off+j]=int16_t(value);
        }
        off+=cols;
    }
}
struct Trial {
    Model &m; const float *x,*test; const int *y,*ty; Result &out;
    double eval(){++out.calls;assert(out.calls<=16);return loss<18>(m,x,y).loss;}
    void query(){
        assert(out.query_calls==0 && out.calls==16);
        Obs o=loss<24>(m,test,ty);out.query=o.loss;out.correct=o.correct;out.query_calls++;
    }
    template<class F> double probe(F fn){
        fn(1);double L=eval();fn(-1);out.undo++;return L;
    }
    template<class F> void finish(F fn){
        fn(1);query();fn(-1);out.undo++;
    }
    double try_dir(const Dir &d,float r){
        return probe([&](int t){change(m,d,r,t);});
    }
};
static void coordinates(Trial &t,uint32_t seed){
    int idx[8],delta[8];
    for(int j=0;j<8;j++){
        uint32_t h=hash32(seed+j);
        do { idx[j]=j<4?int(h%(H*D)):H*D+int(h%(O*H));h=hash32(h+1); }
        while(find(idx,idx+j,idx[j])!=idx+j);
        auto probe=[&](int v){return t.probe([&](int d){t.m.q[idx[j]]+=v*d;});};
        double plus=probe(8192),minus=probe(-8192);
        delta[j]=plus==minus?0:plus<minus?8192:-8192;
    }
    t.finish([&](int dir){for(int j=0;j<8;j++)t.m.q[idx[j]]+=dir*delta[j];});
}
static void mezo(Trial &t,uint32_t seed){
    double slopes[8];uint32_t seeds[8];
    for(int k=0;k<8;k++){
        seeds[k]=hash32(seed+k);
        auto probe=[&](int v){return t.probe([&](int dir){
            for(int i=0;i<N;i++)t.m.q[i]+=dir*v*sign(seeds[k],i);
        });};
        double plus=probe(64),minus=probe(-64);slopes[k]=(plus-minus)/128.;
    }
    t.finish([&](int dir){
        for(int i=0;i<N;i++){
            double g=0;
            for(int k=0;k<8;k++)g+=slopes[k]*sign(seeds[k],i);
            g/=8.;
            t.m.q[i]-=dir*int(nearbyint(512*g/(abs(g)+1e-8)));
        }
    });
}
template<int L> static void walsh(int8_t (&v)[L],uint32_t seed,int k){
    for(int j=0;j<L;j++)v[j]=127*sign(seed,j)*(__builtin_parity(unsigned(j&k))?-1:1);
}
extern "C" void initialize(Bank *bank,uint32_t seed){
    for(int j=0;j<R;j++){
        auto &a=bank->a[j];
        walsh(a.u,hash32(seed),j);walsh(a.v,hash32(seed+1),(233*j+17)%512);
        walsh(a.p,hash32(seed+2),j);walsh(a.z,hash32(seed+3),j);
    }
}
static Atom block(uint32_t seed,int j){
    Atom a{};
    for(int i=j;i<H;i+=3)a.u[i]=127*sign(seed,i);
    for(int i=j;i<O;i+=3)a.p[i]=127*sign(seed+H,i);
    for(int i=0;i<D;i++)a.v[i]=127*sign(seed+H+O,i);
    for(int i=0;i<H;i++)a.z[i]=127*sign(seed+D+H+O,i);
    return a;
}
// Project the ordered covariance update onto a rank-one product's two
// factors. Process low indices first so residual terms still use old data.
template<int M> static void requant(int8_t (&v)[M],const float *dx){
    float scale=norm(v),mx=0;
    for(int i=0;i<M;i++)mx=max(mx,abs(v[i]/scale+dx[i]));
    if(mx>0)for(int i=0;i<M;i++)v[i]=int8_t(nearbyintf(127*(v[i]/scale+dx[i])/mx));
}
template<int M,int K> static void update(int8_t (&u)[M],int8_t (&v)[K],const Dir &res,float rate){
    float du[M]={},dv[K]={};
    for(int j=0;j<res.count;j++){
        auto &b=*res.a[j];
        const int8_t *p=M==H?b.u:b.p,*z=M==H?b.v:b.z;
        float x=0,y=0;
        for(int i=0;i<M;i++)x+=float(u[i])*p[i];
        for(int i=0;i<K;i++)y+=float(v[i])*z[i];
        float c=rate*(M==H?res.first[j]:res.last[j])/sqrtf(float(M*K));
        float cx=c*x/norm(u),cy=c*y/norm(v);
        for(int i=0;i<M;i++)du[i]+=cy*p[i];
        for(int i=0;i<K;i++)dv[i]+=cx*z[i];
    }
    requant(u,du);requant(v,dv);
}
static void evolve(Bank &bank,Atom *side,const float *g,const float *r){
    float ss=1e-12;
    for(int i=0;i<R;i++)ss+=g[i]*g[i];
    for(int i=0;i<3;i++)ss+=r[i]*r[i];
    for(int j=0;j<R;j++){
        // Remaining directions after removing slots 0..j, plus three outer.
        // Accumulate both pieces in one temporary direction list.
        Dir residual;
        for(int k=j+1;k<R;k++)residual.add(bank.a[k],g[k]);
        for(int k=0;k<3;k++)residual.add(side[k],r[k]);
        auto &a=bank.a[j];
        update(a.u,a.v,residual,2*g[j]/ss);
        update(a.p,a.z,residual,2*g[j]/ss);
    }
}
static void inner(Trial &t,Bank &bank,uint32_t seed,bool live){
    double base=t.eval(),best=base;
    float g[R],outer[3],sq=0;
    Dir chosen;
    float radius=0;
    for(int j=0;j<R;j++){
        Dir d;d.add(bank.a[j],1);
        double l=t.try_dir(d,64);
        g[j]=float(l-base);sq+=g[j]*g[j];
        if(l<best){best=l;chosen=d;radius=64;}
    }
    Dir ray;
    for(int j=0;j<R;j++)ray.add(bank.a[j],-g[j]/sqrtf(sq+1e-18f));
    int count=live?3:9;
    float hi=min(8192.f,15000.f/max(peak(ray),1e-6f)),lo=min(128.f,hi/4);
    for(int j=0;j<count;j++){
        float r=lo*powf(hi/lo,float(j)/(count-1));
        double l=t.try_dir(ray,r);
        if(l<best){chosen=ray;best=l;radius=r;}
    }
    t.out.chosen=best;
    Atom side[3];
    if(live){
        double num=0,den=0;
        auto ratio=[](float x){return x*x/(x*x+.0001);};
        for(float x:g)num+=ratio(x);
        for(int j=0;j<3;j++){
            side[j]=block(hash32(seed+j),j);
            Dir d;d.add(side[j],1);
            double plus=t.try_dir(d,64),minus=t.try_dir(d,-64);
            outer[j]=float((plus-minus)/2);
            den+=ratio(outer[j]);
        }
        t.out.proxy=num/(num+den+1e-18);t.out.outer=6;
    }
    t.finish([&](int d){change(t.m,chosen,radius,d);});
    if(live)evolve(bank,side,g,outer);
}
extern "C" void play(Model *m,Bank *b,int arm,uint32_t seed,const float *x,const int *y,const float *test,const int *ty,Result *out){
    *out={};
    Trial t{*m,x,test,y,ty,*out};
    if(arm==0)coordinates(t,seed);
    else if(arm==1)mezo(t,seed);
    else inner(t,*b,seed,arm==4);
    assert(out->calls==16 && out->query_calls==1);
}
