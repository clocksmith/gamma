/* Short integer programs. No state besides the packet and the edited table. */
#include <stdint.h>
#include <stddef.h>
#include <time.h>
#include <string.h>
#define N 27
#define ROWS (N*N)
#define BYTES (ROWS*N*sizeof(int16_t))
#define NOINLINE __attribute__((noinline))
static uint32_t word(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1]<<8) |
           ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
}
static int op(int16_t *w, uint32_t code, int sign) {
    unsigned r=code&1023, a=(code>>10)&31, b=(code>>15)&31;
    int k=(code>>20)&511;
    if (r>783 || a>=N || (b>=N && b!=31) || a==b || k<1 || k>256 || (code>>30)) return 0;
    if ((code>>29)&1) k=-k;
    k*=sign;
    unsigned first=r, stride=1, count=1;
    if (r==783) { first=0; count=ROWS; }
    else if (r>=756) { first=(r-756)*N; count=N; }
    else if (r>=729) { first=r-729; count=N; stride=N; }
    /* Check the entire block before changing even one coordinate. */
    for(unsigned j=0;j<count;j++) {
        int16_t *t=w+N*(first+j*stride);
        int x=(int)t[a]+k;
        if(x<INT16_MIN || x>INT16_MAX) return 0;
        if(b!=31) {
            int y=(int)t[b]-k;
            if(y<INT16_MIN || y>INT16_MAX) return 0;
        }
    }
    for(unsigned j=0;j<count;j++) {
        int16_t *t=w+N*(first+j*stride);
        t[a]=(int16_t)((int)t[a]+k);
        if(b!=31)t[b]=(int16_t)((int)t[b]-k);
    }
    return 1;
}
NOINLINE int execute(int16_t *w,const uint8_t *p,size_t size,int dir) {
    if(size<8 || memcmp(p,"REV1",4) || word(p+4)>48 || size!=8+4*word(p+4)
       || (dir!=1 && dir!=-1))return 0;
    int n=(int)word(p+4);
    for(int i=0;i<n;i++){
        int j=dir>0?i:n-1-i;
        if(!op(w,word(p+8+4*j),dir)){
            while(i>0){
                --i; j=dir>0?i:n-1-i;
                if(!op(w,word(p+8+4*j),-dir))return -1;
            }
            return 0;
        }
    }
    return 1;
}
static uint64_t tick(void) {
    struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t);
    return (uint64_t)t.tv_sec*1000000000ULL+(uint64_t)t.tv_nsec;
}
NOINLINE static void snapshot(void *to,const void *from){memcpy(to,from,BYTES);}
/* One preallocated copy slot only in the comparison arms. No Python dispatch inside timing. */
int bench(int16_t *w,int16_t *backup,const uint8_t *p,size_t n,int count,uint64_t *out){
    for(int i=0;i<count;i++){
        if(i%2) {
            uint64_t t=tick();
            snapshot(backup,w);
            out[4*i+2]=tick()-t;
            if(execute(w,p,n,1)!=1) return 0;
            t=tick();
            snapshot(w,backup);
            out[4*i+3]=tick()-t;
        }
        uint64_t t=tick();
        if(execute(w,p,n,1)!=1)return 0;
        uint64_t u=tick();
        if(execute(w,p,n,-1)!=1)return 0;
        uint64_t v=tick();
        out[4*i]=u-t; out[4*i+1]=v-u;
        if(i%2==0){
            t=tick();
            snapshot(backup,w);
            out[4*i+2]=tick()-t;
            if(execute(w,p,n,1)!=1)return 0;
            t=tick();
            snapshot(w,backup);
            out[4*i+3]=tick()-t;
        }
        if(memcmp(backup,w,BYTES))return 0;
    }
    return 1;
}
