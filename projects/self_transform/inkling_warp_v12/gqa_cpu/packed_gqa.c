/* Local implementation boundary. Common cryptographic tree and exact integer
   helpers, but no decoder, direction order, or pair traversal shared with CL12. */
#define lift prior_scalar
#define fp_write prior_layout_write
#include "vector.c"
#undef fp_write
#undef lift

extern int lift(float *,int,int,int,const Instruction *,int,int64_t *);

#ifdef __AVX512F__
enum { PAIRS=1024 };
typedef struct {
    int32_t a[PAIRS],b[PAIRS],c[PAIRS],p[PAIRS],q[PAIRS],dx[PAIRS],dy[PAIRS];
} Layer;

static void prepare(const Instruction *op,Layer *d){
    for(int j=0;j<PAIRS;j++){
        const int8_t *v=op->factors+H+5*j;
        const int real=op->mode==REAL;
        const int spin=op->mode==TURN || op->mode==BOTH;
        const int waves=op->mode==WAVE || op->mode==BOTH;
        d->a[j]=spin||real?16*v[0]:0;
        d->b[j]=spin?sine_coeff(d->a[j]):(real?16*v[1]:0);
        d->c[j]=real?16*v[2]:d->a[j];
        d->p[j]=waves?v[1]:0;
        d->q[j]=waves?v[2]:0;
        d->dx[j]=v[3];
        d->dy[j]=v[4];
    }
}

static inline void step(vec *x,vec *y,__mmask16 mask,const Instruction *op,
                        const Layer *f,int j,vec row,const int32_t *lut){
    vec a=*x,b=*y;
    vec dx=mul(get(f->dx+j),row),dy=mul(get(f->dy+j),row);
    const int turn=op->mode==TURN || op->mode==BOTH || op->mode==REAL;
    const int waves=op->mode==WAVE || op->mode==BOTH;
    if(op->sign>0){
        if(turn){
            a=sub(a,scale14(b,get(f->a+j)));
            b=add(b,scale14(a,get(f->b+j)));
            a=sub(a,scale14(b,get(f->c+j)));
        }
        if(waves){
            a=add(a,periodic(b,get(f->p+j),lut));
            b=add(b,periodic(a,get(f->q+j),lut));
        }
        a=add(a,dx); b=add(b,dy);
    }else{
        a=sub(a,dx); b=sub(b,dy);
        if(waves){
            b=sub(b,periodic(a,get(f->q+j),lut));
            a=sub(a,periodic(b,get(f->p+j),lut));
        }
        if(turn){
            a=add(a,scale14(b,get(f->c+j)));
            b=sub(b,scale14(a,get(f->b+j)));
            a=add(a,scale14(b,get(f->a+j)));
        }
    }
    *x=_mm512_mask_mov_epi32(*x,mask,a);
    *y=_mm512_mask_mov_epi32(*y,mask,b);
}

/* Both pairings close on four words. A member can be skipped in one pair and
   still belong to an eligible pair in the next operation. */
static inline void orbit(float *z,int j,const Layer *w,const Instruction *ops,vec *row,
                         int count,const int32_t *lut){
    vec a=_mm512_loadu_si512(z),b=_mm512_loadu_si512(z+128);
    vec c=_mm512_loadu_si512(z+384),d=_mm512_loadu_si512(z+512);
    __mmask16 ma=65535,mb=65535,mc=65535,md=65535;
    vec x=integer(a,&ma),y=integer(b,&mb),u=integer(c,&mc),v=integer(d,&md);
    for(int k=0;k<count;k++){
        if(ops[k].axis==0){
            step(&x,&y,ma&mb,ops+k,w+k,j,row[k],lut);
            step(&u,&v,mc&md,ops+k,w+k,j+128,row[k],lut);
        }else{
            step(&x,&v,ma&md,ops+k,w+k,j,row[k],lut);
            step(&u,&y,mc&mb,ops+k,w+k,j+128,row[k],lut);
        }
    }
    _mm512_storeu_si512(z,shifted(a,x,ma));
    _mm512_storeu_si512(z+128,shifted(b,y,mb));
    _mm512_storeu_si512(z+384,shifted(c,u,mc));
    _mm512_storeu_si512(z+512,shifted(d,v,md));
}

static void transfer(float *x,int r,int count,const Instruction *operations,const Layer *values,const int32_t *lut){
    vec row[MAX_OPS];
    for(int k=0;k<count;k++)row[k]=vv(operations[k].factors[r]*(1<<operations[k].shift));
    for(int g=0;g<8;g+=2){
        for(int d=0;d<128;d+=16)orbit(x+384*g+d,128*g+d,values,operations,row,count,lut);
    }
}
#endif

/* Internal only. A valid proof under exclusive ownership, or a successful
   scalar preflight of every layer, is required before the first call. */
int fp_write(float *words,int height,int n,const Instruction *ops,uint8_t *digests){
    if(!words || !digests || !ops || (height%ROWS) || height<1 || height>H || n<1 || n>MAX_OPS)return -1;
    for(int k=0;k<n;k++){
        if(!ops[k].factors || (ops[k].sign!=1 && ops[k].sign!=-1) ||
           ops[k].shift<0 || ops[k].shift>5 || ops[k].axis<0 || ops[k].axis>1 ||
           ops[k].mode<0 || ops[k].mode>4)return -1;
    }
#ifdef __AVX512F__
    Layer values[MAX_OPS];
    int32_t lut[1024];
    for(int i=0;i<1024;i++)lut[i]=table[i];
    for(int k=0;k<n;k++)prepare(ops+k,values+k);
#ifdef _OPENMP
    #pragma omp parallel for schedule(static)
#endif
    for(int j=0;j<height/ROWS;j++){
        for(int r=j*ROWS;r<j*ROWS+ROWS;r++)transfer(words+r*W,r,n,ops,values,lut);
        hash_leaf(words+j*CHUNK,digests+j*32);
    }
    return 0;
#else
    int64_t counts[4];
    if(lift(words,0,height,n,ops,1,counts)!=0)return -1;
    return fp_tree(words,height,digests);
#endif
}
