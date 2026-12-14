/* CPU reference. Exclusion and all inverse coefficients are functions of live words.
   The caller owns the matrices exclusively for both sweeps. */
#include <stdint.h>
#include <limits.h>
#include <stdlib.h>
#include <string.h>
#include <float.h>

_Static_assert(FLT_RADIX==2 && FLT_MANT_DIG==24 && sizeof(float)==4 && CHAR_BIT==8,"float");
enum { W=3072, H=2304, WIDTH=1536, MAX_OPS=15, GRID=1<<23, LIMIT=1<<24, D=16384 };
enum { SHIFT, TURN, WAVE, BOTH, REAL };
static const int16_t table[1024]={
#include "cycle.inc"
};

typedef struct {
    int32_t axis, mode, shift, sign;
    const int8_t *factors; /* c=0..2303, then 1536 groups of (t,g,h,A,B) */
} Instruction;

static inline int32_t nearest(int64_t a) {
    return (int32_t)(a<0 ? -((-a+D/2)>>14) : (a+D/2)>>14);
}

static inline int32_t sine_coeff(int32_t a) {
    /* 2 * (a/D) / (1 + (a/D)^2) in the same units as a */
    int64_t z=(int64_t)D*D+a*a;
    int64_t n=2*(int64_t)abs(a)*D*D;
    return (a<0?-1:1)*(int32_t)((n+z/2)/z);
}

static inline int32_t wave(int32_t code, int32_t gain) {
    uint32_t k=(((uint32_t)code+512u)>>10)&1023u;
    return nearest((int64_t)table[k]*256*gain);
}

static inline int32_t read_code(float v,int32_t *code) {
    uint32_t word;
    memcpy(&word,&v,4);
    uint32_t u=word&0x7fffffffu;
    if (u>=0x7f800000u) return -1;
    if (word==0x80000000u || u>=0x40000000u) return 0;
    float g=v*GRID;
    int32_t i=(int32_t)g;
    if ((float)i!=g || (i==0 && word!=0)) return 0;
    *code=i;
    return 1;
}

static inline int one(int32_t *x,int32_t *y,const int8_t *coeff,
                      int32_t row,const Instruction *op) {
    int32_t m=op->mode;
    int32_t turn=m==TURN || m==BOTH, harmonic=m==WAVE || m==BOTH;
    int32_t a=(turn || m==REAL)?coeff[0]*16:0;
    int32_t b=turn?sine_coeff(a):(m==REAL?coeff[1]*16:0);
    int32_t c=(m==REAL)?coeff[2]*16:a;
    int32_t dx=row*coeff[3],dy=row*coeff[4];
    int32_t u=*x,v=*y;
    if (op->sign==1) {
        u-=nearest((int64_t)a*v);
        v+=nearest((int64_t)b*u);
        u-=nearest((int64_t)c*v);
        if (harmonic) {
            u+=wave(v,coeff[1]);
            v+=wave(u,coeff[2]);
        }
        u+=dx; v+=dy;
    } else {
        u-=dx; v-=dy;
        if (harmonic) {
            v-=wave(u,coeff[2]);
            u-=wave(v,coeff[1]);
        }
        u+=nearest((int64_t)c*v);
        v-=nearest((int64_t)b*u);
        u+=nearest((int64_t)a*v);
    }
    /* Strict grid bound at each specialist boundary. */
    if (u<=-LIMIT || u>=LIMIT || v<=-LIMIT || v>=LIMIT) return 0;
    *x=u; *y=v;
    return 1;
}

static inline int channel(int base,int local) {
    return base+(local&1)+((local&6)<<5);
}

static inline int plane(int low,int bits) {
    return (low&(bits-1)) + ((low >> 1) & -bits);
}

/* Eight-element orbits close under flipping coordinate bits 0, 6, 7.
   Each sweep sees the whole requested sequence in registers, including
   the two inverses and replay needed for a peel. One owner per word. */
int lift(float *weights,int query,int height,int n,const Instruction *ops,int commit,int64_t *report) {
    if (!weights || !ops || !report || query<0 || query>1 || height<1 || height>H ||
        n<1 || n>MAX_OPS || (commit!=0 && commit!=1)) return -1;
    for (int k=0;k<n;k++) {
        if (!ops[k].factors || ops[k].mode<SHIFT || ops[k].mode>REAL ||
            ops[k].axis<0 || ops[k].axis>2 || ops[k].shift<0 || ops[k].shift>5 ||
            (ops[k].sign!=1 && ops[k].sign!=-1)) return -2;
    }
    int64_t bad=0,skipped=0,moved=0,invalid=0;
    const int count=height*(W/8);
#ifdef _OPENMP
    #pragma omp parallel for schedule(static) reduction(+:bad,skipped,moved,invalid)
#endif
    for (int j=0;j<count;j++) {
        int group=query?j/height:j%(W/8);
        int r=query?j%height:j/(W/8);
        int base=(group/32)*256+(group%32)*2;
        int32_t q[8]={0},before[8]={0};
        int valid=0;
        for (int i=0;i<8;i++) {
            int col=channel(base,i);
            int p=query?col*height+r:r*W+col;
            int ok=read_code(weights[p],&q[i]);
            invalid+=ok<0;
            valid|=(ok>0)<<i;
            before[i]=q[i];
        }
        for (int k=0;k<n;k++) {
            const Instruction *op=&ops[k];
            int32_t row=op->factors[r]*(1<<op->shift);
            int m=1<<op->axis;
            int bit=op->axis==0?1:op->axis==1?64:128;
            for (int p=0;p<4;p++) {
                int i=(p&(m-1))|((p& -m)<<1),other=i|m;
                int mask=(1<<i)|(1<<other);
                if ((valid&mask)!=mask) { skipped++;continue; }
                int c=plane(channel(base,i),bit);
                const int8_t *v=op->factors+H+5*c;
                bad+=!one(q+i,q+other,v,row,op);
            }
        }
        for (int i=0;i<8;i++) {
            if (q[i]==before[i]) continue;
            moved++;
            if (commit) {
                int col=channel(base,i);
                weights[query?col*height+r:r*W+col]=(float)q[i]*(1.f/GRID);
            }
        }
    }
    report[0]=bad; report[1]=invalid; report[2]=skipped; report[3]=moved;
    return (bad || invalid)?1:0;
}
