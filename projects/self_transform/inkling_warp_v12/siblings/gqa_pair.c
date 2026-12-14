/* Exactly the CL12 change of one pair. The two pairings form closed four-word
 * groups. The third head is not a scratch register and is never accessed. */
#define lift old_cl12_lift
#include "pair.c"
#undef lift

int lift(float *weights,int query,int height,int n,const Instruction *ops,int commit,int64_t *report) {
    if (!weights || !ops || !report || query!=0 || height<1 || height>H ||
        n<1 || n>MAX_OPS || (commit!=0 && commit!=1)) return -1;
    for (int k=0;k<n;k++) {
        if (!ops[k].factors || ops[k].mode<SHIFT || ops[k].mode>REAL ||
            (ops[k].axis!=0 && ops[k].axis!=1) || ops[k].shift<0 || ops[k].shift>5 ||
            (ops[k].sign!=1 && ops[k].sign!=-1)) return -2;
    }
    int64_t bad=0,skipped=0,moved=0,invalid=0;
#ifdef _OPENMP
    #pragma omp parallel for schedule(static) reduction(+:bad,skipped,moved,invalid)
#endif
    for(int r=0;r<height;r++) for(int group=0;group<8;group+=2) {
        float *p=weights+r*W+384*group;
        for(int d=0;d<128;d++) {
            int32_t before[4]={0},u[4]={0},valid=0;
            for(int j=0;j<4;j++){
                int offset=384*(j/2)+128*(j%2)+d;
                int ok=read_code(p[offset],&u[j]);
                invalid+=ok<0;
                valid|=(ok>0)<<j;
                before[j]=u[j];
            }
            for(int k=0;k<n;k++){
                const Instruction *op=ops+k;
                int32_t row=op->factors[r]*(1<<op->shift);
                for(int m=0;m<2;m++){
                    int a=2*m,b=2*(m^op->axis)+1;
                    int mask=(1<<a)|(1<<b);
                    if((valid&mask)!=mask){skipped++;continue;}
                    const int8_t *v=op->factors+H+5*((group+m)*128+d);
                    bad+=!one(u+a,u+b,v,row,op);
                }
            }
            for(int j=0;j<4;j++) if(u[j]!=before[j]){
                int offset=384*(j/2)+128*(j%2)+d;
                moved++;
                if(commit)p[offset]=(float)u[j]*(1.f/GRID);
            }
        }
    }
    report[0]=bad;report[1]=invalid;report[2]=skipped;report[3]=moved;
    return (bad || invalid)?1:0;
}
