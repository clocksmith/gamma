/* Finite state paths for two or three *neighboring weight offsets* per action.
   work[0..n) contains (interval width << 4) + current word offset.
   Read and verify against actual BF16 cast runs in the projection driver.
   No software or external content supplied by an adapter is accepted here. */
#include <stdint.h>
#include <string.h>
enum { CAP=64, STEPS=64, LEGS=8, MOD=256, MAXMASK=27, DEAD=300 };
typedef uint8_t U;
typedef uint16_t H;
typedef struct {
    U group[LEGS][64]; /* phase index at each triplet modulo four */
    U table[4][MOD][CAP/4]; /* endpoint given output, phase and old high bits */
    U low[4][MOD];
    int count;
} Tap;
static int turn(int u,int v,int size){
    int z=0;
    for (int d=1;d<size;d*=4)z|=(((u/d)+(v/d))&3)*d;
    return z;
}
static int fn(int mode,const U *a,int x,int y,int z,int size){
    if(mode==0||mode==1){
        int c=a[0]*(x&1)^a[1]*(y&1)^a[2]*(z&1);
        if(mode==1)c^=(a[3]*(x>>1))^(a[4]*(y>>1))^(a[5]*(z>>1));
        return c;
    }
    if(mode==2)return (x*a[0]+y*a[1]+z*a[2])%size;
    int u=0;
    for(int d=1;d<size;d*=4){
        int v=x*(a[0]/d)+y*(a[1]/d)+z*(a[2]/d);
        if(mode==4)v+=x*y*(a[3]/d)+x*z*(a[4]/d)+y*z*(a[5]/d);
        u|=(v&3)*d;
    }
    return u;
}
static int init(Tap *c,int mode,int n,const U *key){
    if(mode<0||mode>4||(n!=16&&n!=64))return 1;
    c->count=n;
    int m=n*4;
    for(int j=0;j<LEGS;j++){
        const U *k=key+6*j;
        if(!(k[0]&1)||(k[1]&3)!=2||!(k[2]&1))return 2;
        for(int i=0;i<6;i++){
            if(k[i]>=m||(i>=3&&((k[i]&3)||((mode!=1&&mode!=4)&&k[i]))))return 3;
        }
        for(int g=0;g<64;g++)
            c->group[j][g]=(U)fn(mode,k,g&3,(g>>2)&3,g>>4,m);
    }
    for(int f=0;f<m;f++)for(int state=0;state<n;state++){
        int z=(mode<=1?state^f:mode==2?(state+f)%m:turn(state,f,m));
        c->low[z&3][f]=state&3;
        c->table[z&3][f][state>>2]=(U)(z>>2);
    }
    return 0;
}
static int candidates(int width,int t){
    /* start x−1, x, x+1 in increasing order, excluding illegal moves */
    return 1+(t>0)+(t+1<width);
}
static int solve(const Tap *c,int n,int digits,U *words,const U *want,int apply){
    if(digits<1||digits>STEPS||n<digits*2||n>digits*3)return -1;
    const int count=c->count;
    H mem[2][CAP],trace[STEPS][CAP];
    H *old=mem[0],*nw=mem[1];
    for(int j=0;j<count;j++)old[j]=j?DEAD:0;
    for(int i=0;i<digits;i++){
        int p=(i*n)/digits;
        int k=((i+1)*n)/digits-p;
        U lo[3],a[3],len[3];
        for(int j=0;j<3;j++){
            int val=(j<k?words[p+j]:16);
            int w=val>>4,t=val&15;
            if(w<(j<k?2:1)||w>7||t>=w)return -2;
            len[j]=(U)candidates(w,t);a[j]=t;lo[j]=t-(t>0);
        }
        int d=want[i];
        if(d>3)return -3;
        for(int j=0;j<count;j++)nw[j]=DEAD;
        const U *group=c->group[i&7],*from=c->low[d];
        for(int x=lo[0];x<lo[0]+len[0];x++)
        for(int y=lo[1];y<lo[1]+len[1];y++)
        for(int z=lo[2];z<lo[2]+len[2];z++){
            int u=group[(x&3)|((y&3)<<2)|((z&3)<<4)];
            int t=from[u],cost=(a[0]!=x)+(a[1]!=y)+(a[2]!=z);
            const U *end=c->table[d][u];
            H record=(H)(x+(y<<3)+(z<<6));
            for(int h=0;h<count/4;h++){
                int q=t+4*h,b=end[h],trial=old[q]+cost;
                if(trial<nw[b]){
                    nw[b]=(H)trial;
                    if(apply)trace[i][b]=(H)(record|(q<<9));
                }
            }
        }
        H *tmp=old;old=nw;nw=tmp;
    }
    int st=0;
    for(int j=1;j<count;j++)if(old[j]<old[st])st=j;
    int changes=old[st];
    if(changes>n)return -4;
    if(apply){
        int moved=0;
        for(int i=digits-1;i>=0;i--){
            H record=trace[i][st];
            for(int j=i*n/digits;j<(i+1)*n/digits;j++){
                U v=(record&7),a=words[j];
                int delta=(int)v-(a&15);
                if(delta>1||delta< -1||v>=(a>>4))return -5;
                words[j]=(a&240)|v;
                moved+=delta!=0;record>>=3;
            }
            st=trace[i][st]>>9;
        }
        if(st||moved!=changes)return -6;
    }
    return changes;
}
/* Boundary format is u32 start, number of physical offsets, u32 digit start,
   number of two-bit labels. The physical driver enforces independent legs. */
int phase_path(int mode,int states,const U *key,int runs,int n,int m,
               const uint32_t *meta,U *words,U *want,H *results,int apply){
    if(runs<1||runs>10000000||n<2||m<1||(apply!=0&&apply!=1))return -7;
    Tap t;
    if(init(&t,mode,states,key))return -8;
    uint32_t p=0,q=0;
    for(int i=0;i<runs;i++,meta+=4){
        if(meta[0]!=p||meta[1]>(uint32_t)n-p||meta[2]!=q||meta[3]>(uint32_t)m-q||
          meta[1]>STEPS*3||meta[3]>STEPS)return -9;
        int a=solve(&t,(int)meta[1],(int)meta[3],words+p,want+q,apply);
        if(a<0)return a;
        results[i]=(H)a;
        p+=meta[1];q+=meta[3];
    }
    return p==(uint32_t)n&&q==(uint32_t)m?0:-10;
}
int phase_read(int mode,int states,const U *key,int runs,int n,int m,
               const uint32_t *meta,const U *words,U *request){
    if(runs<1||runs>10000000||n<2||m<1)return -7;
    Tap t;
    if(init(&t,mode,states,key))return -8;
    uint32_t p=0,q=0;
    for(int i=0;i<runs;i++,meta+=4){
        if(meta[0]!=p||meta[1]>(uint32_t)n-p||meta[2]!=q||meta[3]>(uint32_t)m-q||
          meta[1]>STEPS*3||meta[3]>STEPS||!meta[3]||meta[1]<2*meta[3]||meta[1]>3*meta[3])return -9;
        int state=0;
        for(unsigned j=0;j<meta[3];j++){
            int v=0;
            for(unsigned k=p+(j+1)*meta[1]/meta[3];k>p+j*meta[1]/meta[3];){
                U u=words[--k];
                if((u>>4)<2||(u>>4)>7||(u&15)>=(u>>4))return -2;
                v=4*v+(u&3);
            }
            int t0=t.group[j&7][v];
            int out=mode<=1?state^t0:mode==2?(state+t0)%(4*states):turn(state,t0,4*states);
            request[q+j]=(U)(out&3);
            state=out>>2;
        }
        p+=meta[1];q+=meta[3];
    }
    return p==(uint32_t)n&&q==(uint32_t)m?0:-10;
}
