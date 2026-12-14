/* Elimination witness for a block of 600 observed phase positions.
   A restriction forbids one of three options. The command is never an
   input to the capacity computation. */
#include <stdint.h>
#include <string.h>
enum { COUNT=600, MAXV=197, MENU=15, STUB=3*COUNT, NONE=255 };
typedef uint8_t Tag;
typedef int16_t Ptr;

static int can_route(const Tag *edges,const Tag *b,Ptr *order){
    Ptr heads[MAXV],next[STUB],degree[MAXV],q[MAXV];
    Tag alive[COUNT];
    for(int i=0;i<MAXV;i++){heads[i]=-1;degree[i]=0;}
    int links=0;
    for(int j=0;j<COUNT;j++){
        if(b[j]>1)return -1;
        alive[j]=b[j];
        if(b[j]){
            links++;
            for(int off=3*j;off<3*j+3&&edges[off]!=NONE;off++){
                int t=edges[off];
                next[off]=heads[t];heads[t]=(Ptr)off;
                degree[t]++;
            }
        }
    }
    int top=0,end=0;
    for(int v=0;v<MAXV;v++){
        if(degree[v]<=2)q[end++]=(Ptr)v;
    }
    while(top<end){
        int v=q[top++];
        for(int i=heads[v];i>=0;i=next[i]){
            int j=i/3;
            if(!alive[j])continue;
            alive[j]=0;
            links--;
            for(int p=3*j;p<3*j+3&&edges[p]!=NONE;p++){
                int t=edges[p];
                if(--degree[t]==2)q[end++]=(Ptr)t;
            }
        }
    }
    if(end>MAXV)return -2;
    if(!links&&order)memcpy(order,q,sizeof(q));
    return links==0;
}

static int screen_menu(const Tag *g){
    for(int i=0;i<MENU*COUNT*3;i+=3){
        int a=g[i],b=g[i+1],c=g[i+2];
        if(a>=MAXV||a==b||a==c)return -1;
        if((b>=MAXV&&b!=NONE)||(c>=MAXV&&c!=NONE))return -2;
        if(c!=NONE&&(b==NONE||b==c))return -3;
    }
    return 0;
}
int rate(const Tag *menu,const Tag *pattern,int n,Tag *answer){
    if(n<1||n>1000000||screen_menu(menu))return -1;
    for(int j=0;j<n;j++,pattern+=COUNT+4){
        for(int i=0;i<4;i++) if(pattern[i]>1) return -3;
        answer[j]=0;
        for(int k=0;k<MENU;k++){
            int res=can_route(menu+k*STUB,pattern+4,0);
            if(res<0)return res;
            if(res>0){answer[j]=(Tag)(k+1);break;}
        }
    }
    return 0;
}
