/* Original BF16 words <-> integer centers with a choice of where to put
 * the ambiguity fields. Source words never enter the translation kernel.
 * Requires the checked source alphabet, FP32 nearest-even and no FTZ. */
#ifndef BRIDGE12_CODEC_H
#define BRIDGE12_CODEC_H
#include "../narrow_cpu/registered.c"

#define BLOCK (ROWSPERLEAF*COLS)
#define CAP_BITS 32768u
#define DATA_BYTES (CAP_BITS/8u)
#define SIDE 1
#define INSIDE 2
#define PLAIN 0
#define EMIN (-30)
#define EMAX (-8)
_Static_assert(ROWSPERLEAF==32 && SEGMENTS==6 && LEAVES==216,"layout");

typedef struct { uint8_t bytes[DATA_BYTES]; unsigned size; } Payload;
typedef struct { unsigned low,n,b; } Alphabet;

static inline float power2(int e){return value((uint32_t)(127+e)<<23);}
static inline int signext(uint16_t x){return (int)x-(x&32768u?65536:0);}
static inline unsigned mag(int v){return (unsigned)(v<0?-v:v);}

/* A BF16 boundary exactly representable as a half integer times h.
 * Only the right endpoint of the last cell, 128.5 h, is not representable.
 * Its last included BF16 word is exactly 128 h. */
static inline Alphabet interval(unsigned k,int e){
    unsigned left=0,last;
    float step=power2(e);
    if(!k){
        last=bits(0.5f*step)>>16;
        unsigned n=(last+1)*2;
        return (Alphabet){0,n,width(n)};
    }
    if(k>128)return (Alphabet){(bits((float)k*step)>>16)&32767u,1,0};
    left=(bits(((float)k-0.5f)*step)>>16)+(k&1u);
    last=(bits((k==128?128.0f:((float)k+0.5f))*step)>>16)-(k&1u);
    unsigned n=last-left+1;
    return (Alphabet){left,n,width(n)};
}

static inline int center(uint16_t x,int e){
    return (int)nearbyintf(expand(x,BF)*power2(-e));
}
static inline unsigned ordinal(uint16_t x,unsigned k,Alphabet a){
    unsigned i=(x&32767u)-a.low;
    if(!k&&(x&32768u))i+=a.n/2;
    return i;
}
static inline uint16_t member(int q,unsigned mark,Alphabet a){
    bool neg=q<0;
    if(!q&&mark>=a.n/2){
        neg=true;
        mark-=a.n/2;
    }
    return (uint16_t)((a.low+mark)|(neg?32768u:0));
}

/* These helpers operate only on table entries needing at most 15 bits. */
static inline int append_field(Payload *s,unsigned code,unsigned w){
    if(w>15||s->size+w>CAP_BITS||code>=(1u<<w))return 1;
    for(unsigned k=0;k<w;k++,s->size++){
        s->bytes[s->size>>3]|=(uint8_t)(((code>>k)&1u)<<(s->size&7u));
    }
    return 0;
}
static inline unsigned next_field(const Payload *s,unsigned *pos,unsigned w){
    if(w>15||*pos+w>s->size)return UINT32_MAX;
    unsigned v=0;
    for(unsigned j=0;j<w;j++,(*pos)++)v|=((s->bytes[*pos>>3]>>(*pos&7u))&1u)<<j;
    return v;
}

static int choose_rows(const uint16_t *base,int8_t *exponents){
    for(unsigned j=0;j<ROWSPERLEAF;j++){
        unsigned peak=0;
        for(unsigned k=0;k<COLS;k++){
            unsigned m=base[j*COLS+k]&32767u;
            if(m>peak)peak=m;
        }
        if(!peak||peak>LAST)return 1;
        float top=expand((uint16_t)peak,BF);
        if(top<=24576.f*power2(EMIN-1))return 2;
        int e=EMIN;
        while(e<=EMAX&&top>24576.f*power2(e))e++;
        if(e>EMAX)return 3;
        exponents[j]=(int8_t)e;
    }
    return 0;
}

/* Fill in-place or into a separate preflight tile. The caller must not
 * expose a partially written tile. A nonzero status poisons this attempt. */
static int encode_leaf(uint16_t *output,const uint16_t *source,const int8_t *exponents,
                       int mode,Payload *stream,unsigned *ledger){
    unsigned donors=0,flips=0;
    memset(stream,0,sizeof(*stream));
    for(unsigned j=0;j<ROWSPERLEAF;j++){
        int e=exponents[j];
        if(e<EMIN||e>EMAX)return 1;
        for(unsigned k=0;k<COLS;k++){
            unsigned i=j*COLS+k;
            uint16_t x=source[i];
            if((x&32767u)>LAST)return 1;
            int q=center(x,e);
            unsigned m=mag(q);
            if(m>24576u)return 2;
            if(m>=256u){
                if(m&1u)return 4;
                donors++;
            }else if(m<=128u){
                Alphabet a=interval(m,e);
                unsigned id=ordinal(x,m,a);
                if(id>=a.n||member(q,id,a)!=x||append_field(stream,id,a.b))return 8;
            }
            output[i]=(uint16_t)q;
        }
    }
    if(donors<stream->size&&mode==INSIDE)return 16;
    if(mode==INSIDE){
        unsigned pos=0;
        for(unsigned k=0;k<COLS&&pos<stream->size;k++)
            for(unsigned j=0;j<ROWSPERLEAF&&pos<stream->size;j++){
                unsigned i=j*COLS+k;
                int v=signext(output[i]);
                if(mag(v)>=256u){
                    unsigned bit=next_field(stream,&pos,1);
                    output[i]=(uint16_t)(v+(v<0?-(int)bit:(int)bit));
                    flips+=bit;
                }
            }
        if(pos!=stream->size)return 32;
    }
    if(ledger){
        ledger[0]=donors;
        ledger[1]=stream->size;
        ledger[2]=flips;
    }
    return 0;
}

/* The number of meaningful bits is derivable from the non-carriers.
 * Gather up to CAP_BITS in column-major order, then consume in row-major
 * order. No saved counts or positions are inputs to the inside decoder. */
static int decode_leaf(uint16_t *w,const int8_t *exponents,int mode,Payload *s){
    if(mode==INSIDE){
        memset(s,0,sizeof(*s));
        for(unsigned k=0;k<COLS&&s->size<CAP_BITS;k++)
            for(unsigned j=0;j<ROWSPERLEAF&&s->size<CAP_BITS;j++){
                int q=signext(w[j*COLS+k]);
                if(mag(q)>=256u&&append_field(s,mag(q)&1u,1))return 1;
            }
    }else if(mode!=SIDE||s->size>CAP_BITS)return 1;
    unsigned cursor=0;
    for(unsigned j=0;j<ROWSPERLEAF;j++){
        int e=exponents[j];
        if(e<EMIN||e>EMAX)return 1;
        for(unsigned k=0;k<COLS;k++){
            unsigned i=j*COLS+k;
            int q=signext(w[i]);
            unsigned m=mag(q);
            if(m>24577u)return 2;
            if(m<=128u){
                Alphabet a=interval(m,e);
                unsigned idx=next_field(s,&cursor,a.b);
                if(idx>=a.n)return 4;
                w[i]=member(q,idx,a);
            }else{
                unsigned base=m>=256u?(m&~1u):m;
                unsigned code=bits((float)base*power2(e));
                if((code&65535u)||(code>>16)>LAST)return 8;
                w[i]=(uint16_t)((code>>16)|(q<0?32768u:0));
            }
        }
    }
    if(mode==SIDE&&(cursor+7)/8!=(s->size+7)/8)return 16;
    return 0;
}
#endif
