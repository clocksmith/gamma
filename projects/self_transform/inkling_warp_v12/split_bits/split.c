/* Identical 2^-24 spelling at every split. Only the centers enter the lift.
 * Use the supplied scalar decoder and preserve the entire remainder. */
#if S != 23 && S != 16 && S != 9
#error "unsupported split"
#endif
#define BITS 1
#include "range.c"
enum { WIDTH_FINE=1<<(24-S), STEP=WIDTH_FINE/2 };

static inline int div_near(int v) {
    return v<0?-((-v+STEP/2)/STEP):(v+STEP/2)/STEP;
}

static inline int floor_div(int v,int d) {
    return v<0?-((-v+d-1)/d):v/d;
}

static int split_center(float v,int mode,Cell *out) {
    Cell base;
    out->n=out->r=0;
    if(center(v,mode,&base)!=1||!representable(base))return -1;
    int k=base.n*2+base.r;
    if(abs(k)>=LIMIT)return -1;
    out->n=floor_div(k+WIDTH_FINE/2,WIDTH_FINE);
    out->r=k-WIDTH_FINE*out->n;
    return 1;
}

static float split_render(Cell c,int mode) {
    int k=c.n*WIDTH_FINE+c.r;
    int n=floor_div(k+1,2);
    Cell v={n,k-2*n};
    return render(v,mode);
}

static inline int split_ok(Cell c) {
    int64_t k=(int64_t)c.n*WIDTH_FINE+c.r;
    return k>-LIMIT&&k<LIMIT&&c.r>=-WIDTH_FINE/2&&c.r<WIDTH_FINE/2;
}

static inline int split_wave(int n,int b){
    return div_near(wave(n*STEP,b));
}

static inline int split_one(int32_t *x,int32_t *y,const int8_t *f,
                            int32_t row,const Instruction *op) {
    int m=op->mode,turn=m==TURN||m==BOTH,sine=m==WAVE||m==BOTH;
    int a=(turn||m==REAL)?16*f[0]:0;
    int b=turn?sine_coeff(a):(m==REAL?16*f[1]:0);
    int c=m==REAL?16*f[2]:a;
    int dx=div_near(row*f[3]),dy=div_near(row*f[4]);
    int u=*x,v=*y;
    if(op->sign==1){
        u-=nearest((int64_t)a*v);
        v+=nearest((int64_t)b*u);
        u-=nearest((int64_t)c*v);
        if(sine){u+=split_wave(v,f[1]);v+=split_wave(u,f[2]);}
        u+=dx;v+=dy;
    }else{
        u-=dx;v-=dy;
        if(sine){v-=split_wave(u,f[2]);u-=split_wave(v,f[1]);}
        u+=nearest((int64_t)c*v);
        v-=nearest((int64_t)b*u);
        u+=nearest((int64_t)a*v);
    }
    *x=u;*y=v;
    return 1; /* The fractional domain check immediately follows. */
}

int checked_input(uint32_t u,int *n,int *r) {
    Cell x;
    int valid=split_center(real(u),3,&x);
    *n=x.n;*r=x.r;
    return valid;
}

int checked_output(int n,int r,uint32_t *u) {
    Cell x={n,r};
    if(!split_ok(x))return -1;
    *u=bits(split_render(x,3));
    return 0;
}

#define center split_center
#define render split_render
#define representable split_ok
#define one split_one
