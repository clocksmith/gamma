/* Count errors of conventional unbacked FP16 delivery and nearest
 * source recovery. Inspection only, no source entries persist. */
uint64_t missed(const uint16_t *x,const float *f,int mask) {
    if(mask<=0||mask>15||!fp_ok())return UINT64_MAX;
    uint64_t n=0;
#ifdef _OPENMP
#pragma omp parallel for num_threads(SEGMENTS) schedule(static) reduction(+:n)
#endif
    for(unsigned i=0;i<NSITES*NROW;i++) {
        float d[COLS];
        products(f,i/NROW,i%NROW,(unsigned)mask,d);
        for(unsigned j=0;j<COLS;j++) {
            uint16_t word=x[i*COLS+j];
            float z=expand(ordinary(word,d[j],HALF),HALF);
            uint16_t back=rounded(d[j]==0.0f?z:z-d[j],BF);
            n+=(word!=back);
        }
    }
    return n;
}

int lane_limit(void){return WINDOW;}
