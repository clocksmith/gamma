/* Independent forward evaluation, one coordinate at a time. This unit
   has no encoder, no shortest path implementation, no weight source and
   no calls to functions in turn.c. */
#include <stdint.h>
typedef uint8_t byte;
static int mix(int family,int s,const byte *par,const int *x,int bound){
    if(family<2){
        for(int j=0;j<3;j++){
            if(x[j]%2)s^=par[j];
            if(family==1&&x[j]>=2)s^=par[j+3];
        }
        return s;
    }
    if(family==2)
        return (s+x[0]*par[0]+x[1]*par[1]+x[2]*par[2])%bound;
    /* Powers of i are represented by indices of the four-cycle. */
    int point[6]={x[0],x[1],x[2],x[0]*x[1],x[0]*x[2],x[1]*x[2]};
    int a=0;
    for(int w=1;w<bound;w*=4){
        int total=s/w%4;
        for(int j=0;j<(family==4?6:3);j++)
            total+=point[j]*(par[j]/w%4);
        a+=w*(total%4);
    }
    return a;
}
/* input = installed binary16 words with the singleton and header positions
   removed. Divide by address using this implementation's own boundaries. */
int receive(const uint16_t *data,int n,int count,const byte *rule,
            const uint16_t *width,const uint16_t *low,byte *dest){
    int h=rule[1],family=rule[0];
    if(n<1||n>3072*64||count<1||count>n/8||n>12*count||family>4||
       (h!=16&&h!=64))return -1;
    for(int i=0;i<count;i++)dest[i]=0;
    for(int start=0;start<count;start+=16){
        int stop=start+16<count?start+16:count;
        int first=(int)((int64_t)n*start/count),last=(int)((int64_t)n*stop/count);
        int steps=(stop-start)*4,length=last-first;
        if(length>3*steps||length<2*steps)return -2;
        int s=0;
        int a=first;
        for(int i=0;i<steps;i++){
            int b=first+length*(i+1)/steps;
            if(b-a<2||b-a>3||b>n)return -3;
            int x[3]={0};
            for(int j=a;j<b;j++){
                uint16_t word=data[j];
                int w=width[word],t=(int)word-low[word];
                if(w<2||w>7||t<0||t>=w)return -4;
                x[j-a]=t%4;
            }
            int r=mix(family,s,rule+2+6*(i%8),x,h*4);
            if(r<0||r>=4*h)return -5;
            dest[start+i/4]|=(byte)((r%4)<<(2*(i%4)));
            s=r/4;
            a=b;
        }
    }
    return 0;
}
