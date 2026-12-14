/* Center step is fixed at 2^-23. Only the remainder width changes.
 * This translation unit is compiled once per representation, never per word.
 * build.sh appends the unchanged matrix writer and the unchanged pair bridge. */
#define lift reach_unused_lift
#include "pair.c"
#undef lift
#if BITS != 1 && BITS != 3 && BITS != 7
#error "Expected BITS=1,3,7"
#endif
enum { SCALE=1<<BITS, HIGH=GRID*SCALE, T=(111-BITS)<<7, M=T-128 };
typedef struct {int32_t n,r;} Cell;

static inline uint32_t bits(float v){uint32_t u;memcpy(&u,&v,4);return u;}
static inline float real(uint32_t u){float v;memcpy(&v,&u,4);return v;}

static int floorpart(int b){
    int d=111-BITS-(b>>7);
    return d>=8?0:(128+(b&127))>>d;
}

/* Count the union of BF16 and coarse addresses once. At a fine-tick
 * magnitude in [start,2*start) the denser grid has spacing d. */
static int slot(int j){
    for(int start=256;start<=16384;start*=2){
        int d=start/128<SCALE?start/128:SCALE;
        int free_count=start-start/d;
        if(j<=free_count)return start+j+(j-1)/(d-1);
        j-=free_count;
    }
    return 0; /* unreachable for j<=M+1 */
}

static int index_of(int k){
    if(k<=256||k>=32768)return 0;
    int before=0;
    for(int start=256;start<=16384;start*=2){
        int d=start/128<SCALE?start/128:SCALE;
        if(k<2*start){
            int delta=k-start;
            return delta%d?before+delta-delta/d:0;
        }
        before+=start-start/d;
    }
    return 0;
}

static uint32_t reserved(int k){
    int j=index_of(abs(k));
    if(!j)return 0;
    if(k<0&&j==1)return 0x80000000u;
    j-=k<0;
    if(j>M)return 0;
    int rank=M+1-j,lo=1,hi=T-1;
    while(lo<hi){
        int mid=(lo+hi)/2;
        if(mid-floorpart(mid)>=rank)hi=mid;else lo=mid+1;
    }
    return (uint32_t)lo<<16 | (k<0?0x80000000u:0);
}

static int center(float v,int mode,Cell *c){
    c->n=c->r=0;
    if(mode!=3)return -1;
    int a=read_code(v,&c->n);
    if(a)return a;
    uint32_t u=bits(v),z=u&0x7fffffffu;
    if(z>=bits((float)LIMIT/HIGH))return -1;
    int k=0;
    if(z>=bits(1.0f/HIGH)){
        float q=v*HIGH;
        k=(int)q;
        if((float)k!=q)k=0;
    }
    if(k){
        if(reserved(k))return -1;
    }else{
        int b=(int)(z>>16),negative=(int)(u>>31);
        if((u&65535u)||b>=T)return -1;
        int rank=b-floorpart(b);
        int j=b?negative+M+1-rank:1;
        k=slot(j)*(negative?-1:1);
    }
    int h=k+SCALE/2;
    c->n=h>=0?h/SCALE:-((-h+SCALE-1)/SCALE);
    c->r=k-SCALE*c->n;
    return 1;
}

static inline int representable(Cell c){
    if(c.n<=-LIMIT||c.n>=LIMIT)return 0;
    return !c.r || abs(c.n*SCALE+c.r)<LIMIT;
}

static float render(Cell c,int mode){
    (void)mode;
    if(!c.r)return (float)c.n/GRID;
    int k=c.n*SCALE+c.r;
    uint32_t z=reserved(k);
    return z?real(z):(float)k/HIGH;
}

int scalar_in(uint32_t u,int mode,int32_t *a,int32_t *b){
    Cell c;
    int ok=center(real(u),mode,&c);
    *a=c.n;*b=c.r;
    return ok;
}

int scalar_out(int n,int r,int mode,uint32_t *u){
    Cell c={n,r};
    if(mode!=3||r< -SCALE/2||r>=SCALE/2||!representable(c))return -1;
    *u=bits(render(c,mode));
    return 0;
}
