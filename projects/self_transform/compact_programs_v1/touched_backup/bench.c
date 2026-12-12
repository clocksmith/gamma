// Only hot-path state is the packet, table and (for copies) caller's buffer.
#include "../engine.c"
#define CELLS (ROWS*N)
#define MAP ((CELLS+7)/8)
enum { INVERSE, ROW, CELL, FULL };

// The scratch bitmap doubles as the first part of the destination value
// buffer when possible. The driver reserves max(bitmap, values), then ids.
NOINLINE static unsigned plan(int kind,const uint8_t *p,uint16_t *ids,uint8_t *bits){
    unsigned lim=kind==ROW?ROWS:CELLS, n=0;
    memset(bits,0,(lim+7)/8);
    for(int i=0;i<48;i++){
        uint32_t z=word(p+8+i*4);
        unsigned r=z&1023,a=(z>>10)&31,b=(z>>15)&31;
        unsigned start=r==783?0:r>=756?(r-756)*N:r>=729?r-729:r;
        unsigned cnt=r==783?ROWS:r>=729?N:1,step=r>=729 && r<756?N:1;
        for(unsigned j=0;j<cnt;j++){
            unsigned t=start+j*step;
            unsigned u=kind==ROW?t:t*N+a;
            bits[u/8]|=1u<<(u%8);
            if(kind==CELL && b!=31){
                u=t*N+b;
                bits[u/8]|=1u<<(u%8);
            }
        }
    }
    for(unsigned j=0;j<lim;j++)if(bits[j/8]&(1u<<(j%8)))ids[1+n++]=j;
    ids[0]=n;
    return n;
}
NOINLINE static void transfer(int kind,int16_t *w,int16_t *v,const uint16_t *ids,int save){
    if(kind==FULL || (kind==ROW && ids[0]==ROWS)){
        if(save)snapshot(v,w);else snapshot(w,v);
    }else if(kind==ROW){
        for(int i=0;i<ids[0];i++){
            int16_t *a=w+N*ids[i+1],*b=v+N*i;
            if(save)memcpy(b,a,N*2);else memcpy(a,b,N*2);
        }
    }else{
        for(int i=0;i<ids[0];i++){
            if(save)v[i]=w[ids[i+1]];else w[ids[i+1]]=v[i];
        }
    }
}
// Move from state 48 to 24 without constructing any additional packet.
NOINLINE static int middle(int kind,int16_t *w,int16_t *v,const uint16_t *ids,const uint8_t *p){
    if(kind!=INVERSE)transfer(kind,w,v,ids,0);
    for(int i=0;i<24;i++){
        int j=kind==INVERSE?47-i:i;
        if(!op(w,word(p+8+4*j),kind==INVERSE?-1:1))return 0;
    }
    return 1;
}
NOINLINE static int cycle(int kind,int16_t *w,int16_t *v,uint16_t *ids,const uint8_t *p,int build){
    if(build)plan(kind,p,ids,(uint8_t*)v);
    if(kind!=INVERSE)transfer(kind,w,v,ids,1);
    if(!execute(w,p,200,1))return 0;
    if(kind==INVERSE)return execute(w,p,200,-1);
    transfer(kind,w,v,ids,0);
    return 1;
}
// Independent expected union supplied by driver. Each buffer is sized to the
// frozen program. Audit copies and timing vectors are outside timed regions.
int compare(int16_t *w,const int16_t *base,const int16_t *mid,const int16_t *end,
            const uint8_t *p,int16_t **buf,uint16_t **idx,uint64_t *times){
    if(execute(w,p,200,1)!=1 || memcmp(w,end,BYTES))return 0;
    for(int i=47;i>=0;i--)if(!op(w,word(p+8+i*4),-1))return 0;
    if(memcmp(w,base,BYTES))return 0;
    for(int i=0;i<21001;i++){
        for(int j=0;j<6;j++){
            int k=(i+j)%6, kind=k<4?k:k-3;
            if(k==ROW && !idx[k])kind=FULL;
            int16_t *v=buf[k];
            uint16_t *ids=idx[k];
            uint64_t t=tick();
            if(cycle(kind,w,v,ids,p,k>=4)!=1)return 0;
            times[i*10+k]=tick()-t;
            if(memcmp(w,base,BYTES))return 0;
        }
        for(int j=0;j<4;j++){
            int k=(i+j)%4;
            int kind=k==ROW && !idx[k]?FULL:k;
            if(kind!=INVERSE)transfer(kind,w,buf[k],idx[k],1);
            if(execute(w,p,200,1)!=1)return 0;
            uint64_t t=tick();
            if(!middle(kind,w,buf[k],idx[k],p))return 0;
            times[i*10+6+k]=tick()-t;
            if(memcmp(w,mid,BYTES))return 0;
            memcpy(w,base,BYTES);
        }
    }
    return 1;
}
