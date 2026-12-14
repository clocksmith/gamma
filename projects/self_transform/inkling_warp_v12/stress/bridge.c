/* Vector test bridge to the frozen scalar decoder and actual integer lift.
   Each pair is a separate transaction. Sites.move handles whole matrices. */
#include "residue.c"

/* Signed-byte coefficients, signed row scale and power of two. A stride of
   zero reuses one small instruction list for all inputs. Re-read the FP32
   output for a second call, without any other state from the first call. */
int probe(uint32_t *words, int count, int mode, const int8_t *ins, int stride,
          const int8_t *dirs, int length, uint8_t *stop){
    if(!words||!ins||!dirs||!stop||count<1||length<1||length>MAX_OPS||
       (stride!=0&&stride!=length*7)||mode<2||mode>3)return -1;
    for(int k=0;k<count;++k){
        uint32_t *a=words+2*k;
        Cell x,y;
        if(center(real(a[0]),mode,&x)!=1||center(real(a[1]),mode,&y)!=1)return -2;
        stop[k]=0;
        for(int i=0;i<length;i++){
            const int8_t *p=ins+k*stride+7*i;
            if(p[5]==-128 || p[6]<0 || p[6]>5 || abs(dirs[i])!=1)return -3;
            Instruction op={0,BOTH,p[6],dirs[i],NULL};
            if(!one(&x.n,&y.n,p,p[5]*(1<<p[6]),&op)||
               !representable(x)||!representable(y)){
                stop[k]=(uint8_t)(i+1);
                break;
            }
        }
        if(!stop[k]){
            a[0]=bits(render(x,mode));
            a[1]=bits(render(y,mode));
        }
    }
    return 0;
}
