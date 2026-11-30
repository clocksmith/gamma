/* Exact per-file shortest path. A negative returned ID denotes ESC and its raw byte. */
#include <stdint.h>
#include <stdlib.h>

typedef struct { int32_t primary; int64_t secondary; int32_t next, id; } State;

int parse(const unsigned char *input, int n, const int *edges, const int *ends,
          const int *priority, int id_cost, int literal_cost,
          int *counts, int *output, int *escapes) {
    State *dp = calloc((size_t)n + 1, sizeof(*dp));
    if (!dp) return -1;
    for (int i = n - 1; i >= 0; --i) {
        int raw = input[i];
        State best = {dp[i+1].primary + id_cost + literal_cost,
                      dp[i+1].secondary + 1024, i+1, -1-raw};
        int node = 0;
        for (int j = i; j < n; ++j) {
            node = edges[256*node + input[j]];
            if (!node) break;
            int id = ends[node];
            if (id < 0) continue;
            int a = dp[j+1].primary + id_cost;
            int64_t b = dp[j+1].secondary + priority[id];
            if (a < best.primary || (a == best.primary &&
                (b < best.secondary || (b == best.secondary && id < best.id)))) {
                best = (State){a, b, j+1, id};
            }
        }
        dp[i] = best;
    }
    int length = 0;
    *escapes = 0;
    for (int i = 0; i < n; i = dp[i].next) {
        int id = dp[i].id;
        if (id >= 0) ++counts[id]; else ++*escapes;
        if (output) output[length] = id;
        ++length;
    }
    free(dp);
    return length;
}
