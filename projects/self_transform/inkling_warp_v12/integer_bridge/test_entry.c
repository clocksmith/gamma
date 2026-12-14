/* Independent test entry point, omitted from deployment. */
#include "bridge.c"
int grid_fields(int e,uint16_t *fields){
    if(e<EMIN||e>EMAX||!fp_ok())return -1;
    for(unsigned k=0;k<2*(LAST+1);k++){
        uint16_t x=(uint16_t)(k%(LAST+1)+(k>LAST?32768u:0));
        int q=center(x,e);
        unsigned m=mag(q);
        if(m>128){
            if((m>=256&&(m&1u))||expand(x,BF)!=(float)q*power2(e))return 1;
            fields[2*k]=fields[2*k+1]=0;
        }else{
            Alphabet a=interval(m,e);
            unsigned n=ordinal(x,m,a);
            if(a.b>15||n>=a.n||member(q,n,a)!=x)return 2;
            fields[2*k]=(uint16_t)a.b;
            fields[2*k+1]=(uint16_t)n;
        }
    }
    return 0;
}
