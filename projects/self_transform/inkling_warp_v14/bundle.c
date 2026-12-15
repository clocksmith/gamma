/* Single writer, distinct live CPU tensors. No copies of the input matrices.
   OpenMP (optional) partitions independent row ranges. One validation frontier
   for the whole installation, including the final row of the final tensor. */
#include "../inkling_warp_v13/bhl.c"

typedef struct {
    float *w;
    int8_t *r, *g;
    int64_t scale;
    int32_t m, n, mode, shift, sigma, stride;
} Site14;

/* Reversible additive control. One byte encodes the four odd coefficients
   of a row or column in little-endian 2-bit lanes. The dot product is exact. */
static int dot4(uint8_t a, uint8_t b) {
    int sum = 0;
    for (int k = 0; k < 8; k += 2)
        sum += (2*((a >> k)&3)-3)*(2*((b >> k)&3)-3);
    return sum;
}

static void rank4(BhlFp32Task *t) {
    for (int i = t->row_start; i < t->row_end; i++) {
        float *row = t->weights + (size_t)i*t->N;
        for (int j = 0; j < t->N; j += 2) {
            int64_t a, b;
            int ra = read_q23_fp32(row[j], &a), rb = read_q23_fp32(row[j+1], &b);
            if (ra < 0 || rb < 0) { t->status = -1; return; }
            if (!ra || !rb) { t->skipped_pairs++; continue; }
            t->moved_pairs++;
            const int64_t s = t->sign * t->scale_q38 * BHL_Q14;
            a += nearest_div29_i64(s * dot4(t->r[i], t->g[j]));
            b += nearest_div29_i64(s * dot4(t->r[i], t->g[j+1]));
            if (a <= -BHL_Q23_LIMIT || a >= BHL_Q23_LIMIT ||
                b <= -BHL_Q23_LIMIT || b >= BHL_Q23_LIMIT) { t->status = -2; return; }
            if (t->commit) {
                row[j] = write_q23_fp32(a);
                row[j+1] = write_q23_fp32(b);
            }
        }
    }
}

/* Negative return is a refusal before writes. Positive is an invariant failure
   during commit (concurrent mutation or memory fault): invalidate the session. */
int st14_apply(const Site14 *sites, int count, int sign, int threads,
               int64_t *eligible, int64_t *skipped, int *failed) {
    if (!sites || !eligible || !skipped || !failed || count < 1 || count > 96 ||
        (sign != 1 && sign != -1) || threads < 1 || threads > 16) return -3;
    *eligible = *skipped = 0;
    *failed = -1;
    /* At most 128*128*4*2^14 times a gain, plus the rounding half. */
    for (int i=0; i<count; ++i) {
        const Site14 *p = sites+i;
        if (!p->w || !p->r || !p->g || p->m<1 || p->m>3072 || p->n!=2304 ||
            p->stride<1 || p->stride>1152 || p->n%(2*p->stride) ||
            p->mode<1 || p->mode>4 || (p->mode==4 && p->stride!=1) ||
            p->shift<2 || p->shift>13 || p->sigma<1 ||
            p->scale > 8589934590LL || p->scale < -8589934590LL) {
            *failed = i; return -3;
        }
    }
    bhl_init_lut();
    for (int pass = 0; pass < 2; pass++) {
        int error = 0;
        int64_t valid = 0, skip = 0;
        #ifdef _OPENMP
        #pragma omp parallel for num_threads(threads) schedule(static,1) reduction(+:valid,skip) reduction(max:error)
        #endif
        for (int k=0; k<count*threads; k++) {
            int i=k/threads, j=k%threads;
            const Site14 *p=sites+i;
            BhlFp32Task s = {
                .weights=p->w, .r=p->r, .g=p->g, .M=p->m, .N=p->n,
                .sign=sign, .mode=p->mode, .scale_q38=p->scale,
                .lut_shift=p->shift, .sigma_q23=p->sigma, .stride=p->stride,
                .row_start=p->m*j/threads, .row_end=p->m*(j+1)/threads,
                .commit=pass
            };
            if (p->mode==4) rank4(&s); else bhl_fp32_worker(&s);
            valid += s.moved_pairs;
            skip += s.skipped_pairs;
            int tag = s.status ? (i+1)*4 - s.status : 0;
            if (tag > error) error = tag;
        }
        if (error) {
            *failed = error/4-1;
            return pass ? 1 : -(error%4);
        }
        *eligible = valid;
        *skipped = skip;
    }
    return 0;
}
