/* Caller owns the live buffer and has verified the entire source digest,
 * range admission, packet, component and requested transition under lock.
 * C11 on a little-endian IEEE host. There is no allocation or fallible
 * operation in the commit loop. Each tile holds only eight original words.
 */
#include <stdint.h>
#include <string.h>

enum { LANES=0, COMPACT=1, EXTERNAL=2, DIM=2304, ROWS=64, N=8, START=0x3000 };

static inline uint16_t plain(uint16_t v) { return (uint16_t)((v&0x8fff)|START); }

static inline void unpack(const unsigned char *p, uint16_t v[N]) {
    for(unsigned j=0;j<N;++j)
        v[j]=(uint16_t)(START|p[j]|(((p[8+(j>>1)]>>(4*(j&1)))&15)<<8)|(((p[12]>>j)&1)<<15));
}

static inline void pack(unsigned char *p, const uint16_t v[N]) {
    unsigned signs=0;
    for(unsigned j=0;j<N;++j) {
        p[j]=(unsigned char)v[j];
        signs|=(unsigned)(v[j]>>15)<<j;
    }
    for(unsigned j=0;j<N/2;++j)
        p[8+j]=(unsigned char)(((v[2*j]>>8)&15)|((v[2*j+1]>>4)&240));
    p[12]=(unsigned char)signs;
    p[13]=p[14]=p[15]=0;
}

static inline unsigned payload(const uint16_t *v, unsigned which) {
    unsigned code=0;
    for(unsigned j=0;j<N;++j)code|=((v[j]>>(12+which))&1u)<<j;
    return code^((which<2)?255u:0u);
}

void update(uint16_t *head, const int *ids, int kind, unsigned before, unsigned k,
            const unsigned char *src) {
    const unsigned after=before^(1u<<k);
    const unsigned mask=1u<<(12+k);
    for(int i=0;i<ROWS;++i) {
        uint16_t *w=head+ids[i]*DIM;
        for(int j=0;j<DIM;j+=N) {
            unsigned byte=src?src[(i*DIM+j)/N]:0;
            if(kind==LANES) {
                for(unsigned r=0;r<N;++r) {
                    unsigned h=w[j+r];
                    if(src)h^=((byte>>r)&1)*mask;
                    else h=(h&~mask)|(START&mask);
                    w[j+r]=(uint16_t)h;
                }
            } else {
                unsigned char *p=(unsigned char *)(w+j);
                uint16_t temp[N];
                if(!before){memcpy(temp,p,sizeof temp);pack(p,temp);}
                p[13+k]=(unsigned char)byte;
                if(!after){unpack(p,temp);memcpy(p,temp,sizeof temp);}
            }
        }
    }
}

int readout(const uint16_t *head,const int *ids,int kind,int k,
             const unsigned char *src,const int32_t *bank,
             float *dest,unsigned char *extract) {
    for(int i=0;i<ROWS;++i) {
        const uint16_t *w=head+ids[i]*DIM;
        for(int j=0;j<DIM;j+=N) {
            const unsigned char *p=(const unsigned char *)(w+j);
            uint16_t temp[N];
            if(kind==COMPACT)unpack(p,temp);
            else for(unsigned r=0;r<N;++r)temp[r]=plain(w[j+r]);
            unsigned pos=(i*DIM+j)/N;
            unsigned byte=0;
            if(k>=0)byte=(kind==COMPACT)?p[13+k]:(kind==LANES?payload(w+j,(unsigned)k):src[pos]);
            if(k==1 && byte>240)return 1;
            if(extract)extract[pos]=(unsigned char)byte;
            for(unsigned r=0;r<N;++r) {
                float out;
                unsigned b=(byte>>r)&1u;
                if(k==2)out=b?-1.f:1.f;
                else if(k==1) {
                    int z=(int)((temp[r]&32767)*2+(temp[r]>>15))-30720;
                    out=(float)(z+8192*bank[8*byte+r])*0x1p-17f;
                } else {
                    uint32_t u=((uint32_t)temp[r]<<16)^(b<<31);
                    memcpy(&out,&u,sizeof out);
                }
                dest[i*DIM+j+r]=out;
            }
        }
    }
    return 0;
}
