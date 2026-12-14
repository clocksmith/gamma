#define _POSIX_C_SOURCE 200809L
#include "../narrow_merge/live.c"
#include "registered.h"
#include "wide.h"
#ifdef __APPLE__
#include <CommonCrypto/CommonDigest.h>
#else
#include <openssl/sha.h>
#endif
#ifdef _OPENMP
#include <omp.h>
#endif

size_t fast_bytes(void){return sizeof(Chunk);}
size_t reference_bytes(void){return sizeof(Work)+2*COLS*(ROWSPERLEAF+1)+sizeof(Record);}
size_t slices_bytes(void){return sizeof(Index)*SEGMENTS;}

int width_fast(void){
#ifdef __AVX512F__
    return 512;
#else
    return 0;
#endif
}

int team(void){
    int n=1;
#ifdef _OPENMP
#pragma omp parallel
    {
#pragma omp single
        n=omp_get_num_threads();
    }
#endif
    return n;
}

static inline void sum256(const void *src,size_t n,uint8_t *dst){
#ifdef __APPLE__
    CC_SHA256(src,(CC_LONG)n,dst);
#else
    SHA256((const unsigned char*)src,n,dst);
#endif
}

static inline void leaf(const uint16_t *w,uint8_t *digest){
    sum256(w,2u*COLS*ROWSPERLEAF,digest);
}

static void root(const uint8_t *leaflet,const Index *side,uint8_t *out){
    for(unsigned i=0;i<NSITES;i++)sum256(leaflet+i*32u*PER_SITE,32u*PER_SITE,out+i*32u);
    if(side)sum256(side,sizeof(Index)*SEGMENTS,out+32u*NSITES);
    else memset(out+32u*NSITES,0,32u);
}

static int represent(const uint16_t *start,const float *f,int mode,unsigned mask,
                     unsigned stripe,Index *side,uint8_t *leaves,unsigned *min_free){
    Work w;
    Record inverse;
    uint16_t rendered[ROWSPERLEAF*COLS];
    uint16_t entered[COLS];
    unsigned offset=0;
    *min_free=COLS;
    if(mode)memset(side,0,sizeof(Index));
    for(unsigned j=0;j<PER_SEGMENT;j++){
        unsigned slot=stripe*PER_SEGMENT+j;
        const uint16_t *x=start+slot*COLS;
        displacement(f,slot/NROW,slot%NROW,mask,&w);
        if(!prepare(x,w.delta,HALF,COLS,w.target,&w.code))return 1;
        if(w.code.used>w.code.free||w.code.used+COLS-w.code.free>WINDOW)return 2;
        if(w.code.free-w.code.used<*min_free)*min_free=w.code.free-w.code.used;
        if(mode){
            if(offset+w.code.used>8u*STREAM)return 3;
            for(unsigned k=0;k<w.code.used;k++,offset++){
                side->data[offset>>3]|=(uint8_t)(((w.code.data[k>>3]>>(k&7u))&1u)<<(offset&7u));
            }
        }else if(!embed(w.target,&w.code))return 4;
        if(!decode(w.target,w.delta,HALF,COLS,entered,&inverse,mode?&w.code:NULL)||
               memcmp(entered,x,2u*COLS))return 5;
        memcpy(rendered+(j%ROWSPERLEAF)*COLS,w.target,2u*COLS);
        if((j+1u)%ROWSPERLEAF==0u)leaf(rendered,leaves+32u*(slot/ROWSPERLEAF));
    }
    if(mode)side->bits=offset;
    return 0;
}

/* Read-only operation, before any write to an unregistered destination. */
int registration(const uint16_t *start,const float *f,int mode,int mask,Index *side,
                 uint8_t *leaves,uint8_t *digest,unsigned *margins) {
    if((mode!=0&&mode!=1)||!fp_ok()||mask<=0||mask>15)return -1;
    int error=0;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:error)
#endif
    for(int h=0;h<SEGMENTS;h++){
        if(!fp_ok())error|=16;
        else error|=represent(start,f,mode,(unsigned)mask,(unsigned)h,mode?side+h:NULL,leaves,&margins[h]);
    }
    root(leaves,mode?side:NULL,digest);
    return error;
}

void fingerprint(const uint16_t *w,int mode,const Index *side,uint8_t *leaves,uint8_t *digest){
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static)
#endif
    for(int h=0;h<LEAVES;h++)
        leaf(w+h*COLS*ROWSPERLEAF,leaves+32u*h);
    root(leaves,mode?side:NULL,digest);
}

static inline int segment(uint16_t *w,const float *f,unsigned stripe,unsigned old,unsigned dest,
                          Index *read,Index *write,uint8_t *leaves) {
    Chunk buf;
    unsigned left=0,right=0;
    if(write)memset(write,0,sizeof(Index));
    if(read&&read->bits>STREAM*8u)return 1;
    for(unsigned j=0;j<PER_SEGMENT;j++){
        unsigned slot=stripe*PER_SEGMENT+j;
        uint16_t *row=w+COLS*slot;
        if(old){
            products(f,slot/NROW,slot%NROW,old,buf.d);
            if(!registered_row(row,&buf,1,read,&left))return 2;
        }else memcpy(buf.word,row,sizeof(buf.word));
        if(dest){
            products(f,slot/NROW,slot%NROW,dest,buf.d);
            if(!registered_row(row,&buf,0,write,&right))return 4;
        }else memcpy(row,buf.word,sizeof(buf.word));
        if((j+1)%ROWSPERLEAF==0)
            leaf(row-COLS*(ROWSPERLEAF-1),leaves+32u*(slot/ROWSPERLEAF));
    }
    if(read&&read->bits!=left)return 8;
    if(write)write->bits=right;
    /* Discard every per-row temporary before leaving the calling thread. */
    volatile unsigned char *ptr=(volatile unsigned char *)&buf;
    for(size_t i=0;i<sizeof(buf);i++)ptr[i]=0;
    return 0;
}

/* Requires the caller's live registry and exclusive ownership. Any nonzero
 * return is fatal. The static read-only registration checked all affected rows. */
int transfer_checked(uint16_t *w,const float *f,int old,int dest,int mode,
                     Index *read,Index *write,uint8_t *leaves,uint8_t *digest) {
    if((mode!=0&&mode!=1)||!fp_ok()||old<0||old>15||dest<0||dest>15||dest==old||
            (mode&&(!read||!write||read==write)))return -1;
    int error=0;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(|:error)
#endif
    for(int h=0;h<SEGMENTS;h++){
        if(!fp_ok())error|=16;
        else error|=segment(w,f,(unsigned)h,(unsigned)old,(unsigned)dest,
                           mode?read+h:NULL,mode?write+h:NULL,leaves);
    }
    root(leaves,mode?write:NULL,digest);
    if(mode)memset(read,0,sizeof(Index)*SEGMENTS);
    return error;
}

/* Synthetic equivalence tests. Never admit a state with fewer than
 * COLS-WINDOW excess donors to the production entry point. */
int validate_row(const uint16_t *x,const float *d,int mode,int *flag) {
    Record oracle;
    Chunk fast;
    Index side;
    uint16_t ref[COLS],y[COLS];
    if(!fp_ok()||!prepare(x,d,HALF,COLS,ref,&oracle))return -1;
    if(oracle.used+COLS>oracle.free+WINDOW)return 1;
    if(!mode&&!embed(ref,&oracle))return -2;
    memcpy(fast.d,d,sizeof(fast.d));
    memcpy(fast.word,x,sizeof(fast.word));
    memset(&side,0,sizeof(side));
    unsigned pos=0;
    if(!registered_row(y,&fast,0,mode?&side:NULL,&pos))return -3;
    if(memcmp(y,ref,sizeof(y)))return -4;
    if(mode&&(pos!=oracle.used||memcmp(oracle.data,side.data,(pos+7u)/8u)))return -5;
    side.bits=pos;
    memset(fast.word,0,sizeof(fast.word));
    pos=0;
    if(!registered_row(y,&fast,1,mode?&side:NULL,&pos)||memcmp(x,fast.word,sizeof(y)))return -6;
    if(mode&&pos!=oracle.used)return -7;
    *flag=(int)oracle.used;
    return 0;
}
