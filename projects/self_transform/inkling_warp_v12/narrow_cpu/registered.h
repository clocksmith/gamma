/* Include after the scalar arithmetic. The outward-facing gate accepts only
 * the fixed registry. No caller can admit an unchecked arbitrary menu. */
#ifndef NARROW_REGISTERED_H
#define NARROW_REGISTERED_H

#define WINDOW 128
#define SEGMENTS 6
#define PER_SEGMENT (NSITES*NROW/SEGMENTS)
#define STREAM 4096
#define ROWSPERLEAF 32
#define PER_SITE (NROW/ROWSPERLEAF)
#define LEAVES (NSITES*PER_SITE)

typedef struct {
    uint64_t bits;
    uint8_t data[STREAM];
} Index;

_Static_assert(sizeof(Index)==STREAM+8,"no padding in commitments");
_Static_assert(PER_SEGMENT%ROWSPERLEAF==0,"whole leaves");

typedef struct {
    uint8_t avoid[WINDOW];
    uint16_t where[WINDOW];
    Region choices[WINDOW];
    unsigned items;
} Exceptions;

typedef struct {
    float d[COLS];
    uint16_t word[COLS];
    Exceptions extra;
} Chunk;

/* Avoid a long binary search when the two boundaries are close.
 * Outside the verified local interval use the scalar implementation. */
static inline Region local(uint16_t y,float d,uint16_t nearby) {
    if((nearby&0x7fffu)>LAST)return exact_cell(y,d,HALF);
    unsigned k=order(y);
    unsigned p=location(nearby);
    if(outkey(p,d,HALF)!=k)return exact_cell(y,d,HALF);
    unsigned i=p,j=p+1;
    while(i&&outkey(i-1,d,HALF)==k){
        if(p-i>=6u)return exact_cell(y,d,HALF);
        --i;
    }
    while(j<WORDS&&outkey(j,d,HALF)==k){
        if(j-p>=7u)return exact_cell(y,d,HALF);
        ++j;
    }
    uint8_t solo=0;
    if(j-i==1u)solo=(uint8_t)((k&1u)?(!i||outkey(i-1,d,HALF)!=k-1u):
                                       (j==WORDS||outkey(j,d,HALF)!=k+1u));
    return (Region){(uint16_t)i,(uint16_t)(j-i),solo};
}

static inline int inspect(Exceptions *e,unsigned pos,uint16_t y,float d,uint16_t *w,int undo,int outside) {
    Region a=local(y,d,*w);
    if(!a.n)return 0;
    if(!outside&&pos<WINDOW&&!a.donor)e->avoid[pos]=1;
    if(a.n==1u){
        if(undo)*w=source(a.first);
        else if(location(*w)!=a.first)return 0;
    }else{
        if(e->items>=WINDOW)return 0;
        e->where[e->items]=(uint16_t)pos;
        e->choices[e->items++]=a;
    }
    return 1;
}

/* Source words and delivered words are separate only within a row.
 * NULL stream selects the embedded rule. For a side stream, at is the
 * bit offset within the segment. The streams are pre-zeroed on install. */
static inline int patch(Exceptions *e,uint16_t *row,uint16_t *w,int undo,
                        Index *idx,unsigned *at){
    unsigned p=0;
    for(unsigned m=0;m<e->items;m++){
        unsigned address=e->where[m];
        Region v=e->choices[m];
        unsigned k=width(v.n);
        unsigned code=undo?0:location(w[address])-v.first;
        if(code>=v.n)return 0;
        if(idx){
            unsigned a=*at;
            if(a+k>(undo?idx->bits:8u*STREAM))return 0;
            for(unsigned j=0;j<k;j++,a++){
                if(undo)code|=((idx->data[a>>3]>>(a&7))&1u)<<j;
                else idx->data[a>>3]|=(uint8_t)(((code>>j)&1u)<<(a&7u));
            }
            *at=a;
        }else{
            for(unsigned j=0;j<k;j++,p++){
                while(p<WINDOW&&e->avoid[p])++p;
                if(p==WINDOW)return 0;
                if(undo)code|=(unsigned)(row[p]&1u)<<j;
                else row[p]=(uint16_t)((row[p]&~1u)|((code>>j)&1u));
            }
        }
        if(undo){
            if(code>=v.n)return 0;
            w[address]=source((unsigned)v.first+code);
        }
    }
    return 1;
}

static inline void products(const float *restrict f,unsigned site,unsigned row,
                            unsigned mask,float *restrict d){
    for(unsigned k=0;k<COLS;k++)d[k]=0.0f;
    for(unsigned i=0;i<4;i++){
        if(!(mask&(1u<<i)))continue;
        const float *a=f+(NSITES*i+site)*PER;
        const float *b=a+COLS*FRANK+FRANK*row;
        float b0=b[0],b1=b[1],b2=b[2],b3=b[3];
        for(unsigned j=0;j<COLS;j++){
            float x=0.0f+b0*a[j];
            x+=b1*a[j+COLS];
            x+=b2*a[j+2*COLS];
            x+=b3*a[j+3*COLS];
            d[j]+=x;
        }
    }
}

/* General scalar spacing test used for local differential checks. */
static inline int clear(uint16_t guess,uint16_t y,int prefix){
    int g=(int)(guess&32767u);
    int s=g?((g-1)>>7):-100;
    int e=(int)((y&32767u)>>10);
    int upper=(e?e:1)+112;
    return g<=(int)LAST&&s>=upper-2+prefix;
}

static inline int scalar_row(uint16_t *row,Chunk *buf,int undo,Index *idx,unsigned *pos){
    Exceptions *e=&buf->extra;
    memset(e->avoid,0,WINDOW);
    e->items=0;
    for(unsigned j=0;j<COLS;j++){
        float d=buf->d[j];
        if(undo){
            float v=expand(row[j],HALF);
            buf->word[j]=rounded(d==0.0f?v:v-d,BF);
        }else row[j]=ordinary(buf->word[j],d,HALF);
        if(!clear(buf->word[j],row[j],!idx&&j<WINDOW)){
            if(!inspect(e,j,row[j],d,&buf->word[j],undo,idx!=NULL))return 0;
        }
    }
    return patch(e,row,buf->word,undo,idx,pos);
}

#endif
