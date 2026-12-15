/* Same maps.c, different reversible entry and exit. Exactly one reserved
 * bit per physical word at offset 256..383 of each GQA triplet. */
#include "../integer_bridge/codec.h"

#define FREE14 0x4000u
#define FIELDS 1024u
_Static_assert(BLOCK==3*CAP_BITS && COLS==3*FIELDS,"two editable heads, one passive");

static inline unsigned carrier(unsigned pos){
    return (pos/128u)*384u+256u+(pos&127u);
}

static int mixed_encode(uint16_t *out,const uint16_t *src,const int8_t *exponents,
                        int mode,Payload *p,unsigned *record){
    if(mode!=SIDE && mode!=INSIDE)return encode_leaf(out,src,exponents,mode,p,record);
    memset(p,0,sizeof(*p));
    for(unsigned j=0;j<ROWSPERLEAF;j++){
        int e=exponents[j];
        if(e< -23||e>EMAX)return 1;
        for(unsigned g=0;g<8;g++){
            unsigned first=j*COLS+g*384;
            for(unsigned k=first;k<first+256;k++){
                unsigned word=src[k];
                if((word&32767u)>LAST)return 1;
                int q=center((uint16_t)word,e);
                unsigned m=mag(q);
                if(m>24576u)return 2;
                if(m<=128u){
                    Alphabet a=interval(m,e);
                    unsigned i=ordinal((uint16_t)word,m,a);
                    if(i>=a.n||member(q,i,a)!=word||append_field(p,i,a.b))return 4;
                }
                out[k]=(uint16_t)q;
            }
            for(unsigned k=first+256;k<first+384;k++){
                uint16_t word=src[k];
                if((word&FREE14)||(word&32767u)>LAST)return 8;
                out[k]=word;
            }
        }
    }
    unsigned changed=0;
    if(mode==INSIDE){
        for(unsigned i=0;i<p->size;i++){
            unsigned bit=(p->bytes[i>>3]>>(i&7u))&1u;
            out[carrier(i)]|=(uint16_t)(bit<<14);
            changed+=bit;
        }
    }
    if(record){record[0]=CAP_BITS;record[1]=p->size;record[2]=changed;}
    return 0;
}

static int mixed_decode(uint16_t *w,const int8_t *exponents,int mode,Payload *p){
    if(mode!=SIDE && mode!=INSIDE)return decode_leaf(w,exponents,mode,p);
    if(mode==INSIDE){
        memset(p,0,sizeof(*p));
        p->size=CAP_BITS;
        for(unsigned i=0;i<CAP_BITS;i++){
            uint16_t *loc=w+carrier(i);
            unsigned bit=(*loc>>14)&1;
            p->bytes[i>>3]|=(uint8_t)(bit<<(i&7u));
            *loc&=(uint16_t)~FREE14;
        }
    }else if(p->size>CAP_BITS)return 1;
    unsigned at=0;
    for(unsigned j=0;j<ROWSPERLEAF;j++){
        int e=exponents[j];
        if(e< -23||e>EMAX)return 2;
        for(unsigned g=0;g<8;g++){
            unsigned first=j*COLS+g*384;
            for(unsigned k=first;k<first+256;k++){
                int v=signext(w[k]);
                unsigned m=mag(v);
                if(m>24576u)return 2;
                if(m<=128u){
                    Alphabet a=interval(m,e);
                    unsigned u=next_field(p,&at,a.b);
                    if(u>=a.n)return 4;
                    w[k]=member(v,u,a);
                }else{
                    uint32_t word=bits((float)m*power2(e));
                    if((word&65535u)||(word>>16)>LAST)return 8;
                    w[k]=(uint16_t)((word>>16)|(v<0?32768u:0));
                }
            }
            for(unsigned k=first+256;k<first+384;k++)
                if((w[k]&32767u)>LAST)return 8;
        }
    }
    /* Registration retains the exact bit length in its scratch tile.
       At exit the side pointer describes whole bytes. Allow precisely
       those two lengths and require all padding bits to be zero. */
    if(mode==SIDE&&p->size!=at&&p->size!=((at+7u)&~7u))return 16;
    for(unsigned i=at;i<p->size;i++)if((p->bytes[i>>3]>>(i&7u))&1u)return 16;
    return 0;
}

/* codec.h has already been included. Bind only the two boundary operations,
 * leaving the pair kernels, checks, canonical order and digests unchanged. */
#define encode_leaf mixed_encode
#define decode_leaf mixed_decode
#include "../integer_complex/maps.c"
#undef encode_leaf
#undef decode_leaf

#ifdef PHASE_TEST
int admission_test(const uint16_t *w,int mode,const int8_t *menu){
    int8_t ex[ROWSPERLEAF];unsigned book[3];Sines sinus;
    if(phase_sines(menu,&sinus)||(mode!=SIDE&&mode!=INSIDE))return -1;
    return phase_inspect(w,ex,0,mode,book,menu,&sinus);
}

int corruption_test(const uint16_t *w){
    uint16_t data[BLOCK];int8_t ex[ROWSPERLEAF];Payload p;
    if(choose_rows(w,ex)||mixed_encode(data,w,ex,INSIDE,&p,NULL)||p.size>=CAP_BITS)return -1;
    data[carrier(CAP_BITS-1)]^=FREE14;
    return mixed_decode(data,ex,INSIDE,&p);
}
#endif
