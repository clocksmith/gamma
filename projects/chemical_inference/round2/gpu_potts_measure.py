"""Measured Jetson CUDA restart control for frozen integer Potts instances.

The previous ledger's 0.002 had no pinned physical instance. These results
apply to the seed, Hamiltonian, sampler, threshold, and sweep budget reported
in each row. Power is sampled from named module rails, in watts.
"""
from __future__ import annotations

from array import array
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import argparse
import ctypes as ct
import json
import math
import os
import random
import shutil
import subprocess
import tempfile
import threading
import time


CUDA_SOURCE = r"""
#include <cuda_runtime.h>

__device__ unsigned long long mix(unsigned long long x) {
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

__device__ float uniform(unsigned long long &x) {
    x += 0x9e3779b97f4a7c15ULL;
    return (static_cast<float>(mix(x) >> 41) + 0.5f) * 0x1p-23f;
}

template <typename T>
__device__ T add_warp(T x) {
    for (int d=16; d; d/=2) x += __shfl_down_sync(0xffffffff, x, d);
    return __shfl_sync(0xffffffff, x, 0);
}

__device__ int pair_cost(const short *pair, const short *compact, bool dense,
                         int neighbors, int k, int a, int b) {
    if (dense) return pair[(neighbors*k + b)*k + a];
    return a == b ? 0 : compact[neighbors];
}

__global__ void sample(const short *unary, const short *links, const short *pair,
                       const short *compact, int n, int k, int degree, bool dense,
                       int replicas, int sweeps, int threshold, float t,
                       unsigned long long seed, short *witness, int *hits) {
    __shared__ short state[4][128];
    __shared__ int energy[4];
    __shared__ int slot[4];
    __shared__ int first_hit;
    const int lane = threadIdx.x & 31;
    const int replica = threadIdx.x >> 5;
    unsigned long long rng = mix(seed + 4ULL * blockIdx.x + replica);
    short *chain = state[replica];
    if (lane == 0) {
        slot[replica] = replica;
        for (int i=0; i<n; ++i) chain[i] = min(k-1, int(uniform(rng)*k));
        if (replica == 0) first_hit = 0;
    }
    __syncthreads();
    for (int sweep=1; sweep<=sweeps; ++sweep) {
        float beta = 1.f / (t * (1 << slot[replica]));
        for (int i=0; i<n; ++i) {
            int costs[8], local_min = 1<<29;
            for (int a=lane; a<k; a+=32) {
                int v = unary[i*k+a];
                for (int d=0; d<degree; ++d) {
                    int ix = i*degree+d;
                    v += pair_cost(pair, compact, dense, ix, k, a, chain[links[ix]]);
                }
                costs[a/32] = v;
                local_min = min(local_min, v);
            }
            for (int d=16; d; d/=2)
                local_min = min(local_min, __shfl_down_sync(0xffffffff, local_min, d));
            int floor = __shfl_sync(0xffffffff, local_min, 0);
            float weights[8], local_sum = 0;
            for (int a=lane; a<k; a+=32) {
                float w = expf(-beta * (costs[a/32] - floor));
                weights[a/32] = w;
                local_sum += w;
            }
            float prefix = local_sum;
            for (int d=1; d<32; d*=2) {
                float part = __shfl_up_sync(0xffffffff, prefix, d);
                if (lane >= d) prefix += part;
            }
            float total = __shfl_sync(0xffffffff, prefix, 31);
            float u = lane == 0 ? uniform(rng) : 0;
            float mark = fminf(__shfl_sync(0xffffffff, u, 0) * total, nextafterf(total, 0));
            unsigned voters = __ballot_sync(0xffffffff, prefix > mark && local_sum > 0);
            int winner = __ffs(voters) - 1;
            float left = __shfl_up_sync(0xffffffff, prefix, 1);
            if (lane == winner) {
                float within = mark - (lane == 0 ? 0 : left);
                int selected = lane;
                for (int a=lane; a<k; a+=32) {
                    if (weights[a/32] > 0) selected = a;
                    within -= weights[a/32];
                    if (within < 0) break;
                }
                chain[i] = selected;
            }
            __syncwarp();
        }
        int subtotal = 0;
        for (int i=lane; i<n; i+=32) {
            int a = chain[i];
            subtotal += unary[i*k+a];
            for (int d=0; d<degree; ++d) {
                int ix = i*degree+d, j=links[ix];
                if (i < j)
                    subtotal += pair_cost(pair, compact, dense, ix, k, a, chain[j]);
            }
        }
        int summed = add_warp(subtotal);
        if (lane == 0) energy[replica] = summed;
        __syncthreads();
        if (slot[replica] == 0 && (first_hit == 0) && (summed <= threshold || sweep == sweeps)) {
            for (int i=lane; i<n; i+=32) witness[blockIdx.x*n+i] = chain[i];
            if (lane == 0 && summed <= threshold) first_hit = sweep;
        }
        __syncthreads();
        if (lane == 0 && replica == 0 && replicas > 1) {
            for (int a=(sweep & 1); a+1<replicas; a+=2) {
                int cold=0, hot=0;
                for (int q=0; q<replicas; ++q) {
                    if (slot[q] == a) cold=q;
                    if (slot[q] == a+1) hot=q;
                }
                float gap = (energy[cold]-energy[hot]) / (t * (1 << (a+1)));
                if (logf(uniform(rng)) < gap) {
                    slot[cold] = a+1;
                    slot[hot] = a;
                }
            }
        }
        __syncthreads();
    }
    if (threadIdx.x == 0) hits[blockIdx.x] = first_hit;
}

extern "C" int run_potts(
    const short *unary, const short *links, const short *pairs, const short *compact,
    int n, int k, int degree, int dense, int replicas, int sweeps, int threshold,
    float temp, unsigned long long seed, int starts, short *witness, int *hits, float *ms) {
    short *du=nullptr,*dl=nullptr,*dp=nullptr,*dc=nullptr,*dw=nullptr;
    int *dh=nullptr;
    cudaEvent_t begin=nullptr,end=nullptr;
    cudaError_t status = cudaSuccess;
    size_t pair_entries = dense ? size_t(n)*degree*k*k : 1;
#define CHECK(call) do { status=(call); if (status != cudaSuccess) goto done; } while (0)
    CHECK(cudaMalloc(&du, n*k*sizeof(short)));
    CHECK(cudaMalloc(&dl, n*degree*sizeof(short)));
    CHECK(cudaMalloc(&dp, pair_entries*sizeof(short)));
    CHECK(cudaMalloc(&dc, n*degree*sizeof(short)));
    CHECK(cudaMalloc(&dw, starts*n*sizeof(short)));
    CHECK(cudaMalloc(&dh, starts*sizeof(int)));
    CHECK(cudaMemcpy(du,unary,n*k*sizeof(short),cudaMemcpyHostToDevice));
    CHECK(cudaMemcpy(dl,links,n*degree*sizeof(short),cudaMemcpyHostToDevice));
    CHECK(cudaMemcpy(dp,pairs,pair_entries*sizeof(short),cudaMemcpyHostToDevice));
    CHECK(cudaMemcpy(dc,compact,n*degree*sizeof(short),cudaMemcpyHostToDevice));
    CHECK(cudaEventCreate(&begin));
    CHECK(cudaEventCreate(&end));
    CHECK(cudaEventRecord(begin));
    sample<<<starts,replicas*32>>>(du,dl,dp,dc,n,k,degree,dense,replicas,
                                   sweeps,threshold,temp,seed,dw,dh);
    CHECK(cudaGetLastError());
    CHECK(cudaEventRecord(end));
    CHECK(cudaEventSynchronize(end));
    CHECK(cudaEventElapsedTime(ms,begin,end));
    CHECK(cudaMemcpy(witness,dw,starts*n*sizeof(short),cudaMemcpyDeviceToHost));
    CHECK(cudaMemcpy(hits,dh,starts*sizeof(int),cudaMemcpyDeviceToHost));
done:
    if (begin) cudaEventDestroy(begin);
    if (end) cudaEventDestroy(end);
    cudaFree(du); cudaFree(dl); cudaFree(dp); cudaFree(dc); cudaFree(dw); cudaFree(dh);
    return status;
#undef CHECK
}
extern "C" const char *potts_cuda_error(int code) {
    return cudaGetErrorString(static_cast<cudaError_t>(code));
}
"""


@dataclass(frozen=True)
class Instance:
    n: int
    k: int
    seed: int
    dense: bool
    unary: array
    links: array
    pairs: array
    compact: array
    planted: tuple[int, ...]
    degree: int = 4
    objective: str = "planted"

    def cost(self, state) -> int:
        """Independent scalar CPU predicate in the frozen integer energy units."""
        if len(state) != self.n or any(not 0 <= a < self.k for a in state):
            raise ValueError("invalid state")
        cost = sum(self.unary[i * self.k + a] for i, a in enumerate(state))
        for i, a in enumerate(state):
            for d in range(self.degree):
                ix = i * self.degree + d
                j = self.links[ix]
                if i < j:
                    b = state[j]
                    if self.dense:
                        cost += self.pairs[(ix * self.k + b) * self.k + a]
                    elif a != b:
                        cost += self.compact[ix]
        return cost

    def digest(self) -> str:
        digest = sha256(f"potts-{self.objective}/v1:{self.n}:{self.k}:{self.seed}:{self.dense}".encode())
        for part in (self.unary, self.links, self.pairs, self.compact):
            digest.update(part)
        return digest.hexdigest()


def instance(n: int, k: int, seed: int, dense: bool) -> Instance:
    if not (8 <= n <= 128 and 2 <= k <= 256 and k & (k - 1) == 0):
        raise ValueError("need 8..128 sites and power-of-two K up to 256")
    rng = random.Random(seed)
    shared = rng.randrange(k)
    planted = tuple(rng.randrange(k) if dense else shared for _ in range(n))
    unary = array("h")
    links = array("h")
    compact = array("h")
    step = n // 4 + 1
    offsets = (1, -1, step, -step)
    # Each undirected edge uses one integer cost table. The directed layout
    # keeps the current site's candidate labels contiguous for coalesced reads.
    strengths = {(i, j): rng.randrange(15, 41) for i in range(n) for d in offsets
                 if i < (j := (i + d) % n)}
    for i in range(n):
        unary.extend(0 if a == planted[i] else rng.randrange(1, 9) for a in range(k))
        for d in offsets:
            j = (i + d) % n
            links.append(j)
            compact.append(strengths[min(i, j), max(i, j)])
    pairs = array("h", [0])
    if dense:
        pairs = array("h")
        for ix, j in enumerate(links):
            i = ix // len(offsets)
            flip = i > j
            x, y = sorted((i, j))
            salt = (31*x + 113*y + 173*seed) & 0xffff
            strength = compact[ix]
            for b in range(k):
                good = (b - planted[j] + planted[i]) % k
                if flip:
                    pairs.extend(0 if a == good else strength + ((19*b + 23*a + salt) % 31)
                                 for a in range(k))
                else:
                    pairs.extend(0 if a == good else strength + ((19*a + 23*b + salt) % 31)
                                 for a in range(k))
    return Instance(n, k, seed, dense, unary, links, pairs, compact, planted)


def frustrated_instance(n: int, k: int, seed: int, dense: bool) -> Instance:
    """Freeze signed weights, including a frustrated square in the circulant."""
    if not (8 <= n <= 128 and 2 <= k <= 256 and k & (k - 1) == 0):
        raise ValueError("need 8..128 sites and power-of-two K up to 256")
    rng = random.Random(seed)
    step = n // 4 + 1
    offsets = (1, -1, step, -step)
    cycle = {(0, 1): 1, (1, step + 1): 1, (step, step + 1): 1, (0, step): -1}
    signed = {}
    tables = {}
    for i in range(n):
        for shift in offsets:
            j = (i + shift) % n
            if i >= j:
                continue
            edge = (i, j)
            polarity = cycle[edge] if edge in cycle else rng.choice((-1, 1))
            weight = polarity * rng.randrange(18, 41)
            signed[edge] = weight
            if dense:
                noise = 5 if edge in cycle else 25
                random_entries = rng.randbytes(k*k)
                tables[edge] = array("h", (
                    (weight if a != b else 0) + random_entries[b*k+a] % (2*noise + 1) - noise
                    for b in range(k) for a in range(k)
                ))
    unary = array("h", (rng.randrange(-8, 9) for _ in range(n*k)))
    links, compact, pairs = array("h"), array("h"), array("h")
    for i in range(n):
        for shift in offsets:
            j = (i + shift) % n
            links.append(j)
            edge = min(i, j), max(i, j)
            compact.append(signed[edge])
            if dense:
                table = tables[edge]
                if i < j:
                    pairs.extend(table)
                else:
                    for a in range(k):
                        pairs.extend(table[a::k])
    if not dense:
        pairs.append(0)
    return Instance(n, k, seed, dense, unary, links, pairs, compact, (), objective="signed")


def reference_threshold(case: Instance, starts: int = 6, sweeps: int = 4) -> tuple[int, tuple[int, ...]]:
    """A reproducible attainable cutoff, frozen before CUDA and verified exactly."""
    rng = random.Random(0x5a170000 + case.seed)
    best = None
    for _ in range(starts):
        state = [rng.randrange(case.k) for _ in range(case.n)]
        for _ in range(sweeps):
            for i in rng.sample(range(case.n), case.n):
                here = i*case.k
                values = list(case.unary[here:here + case.k])
                for d in range(case.degree):
                    ix = i*case.degree+d
                    b = state[case.links[ix]]
                    if case.dense:
                        addr = (ix*case.k+b)*case.k
                        values = [v+w for v, w in zip(values, case.pairs[addr:addr+case.k])]
                    else:
                        # Add the common disagreement cost to all labels by
                        # subtracting it only for the neighbor's active label.
                        values[b] -= case.compact[ix]
                minimum = min(values)
                state[i] = rng.choice([a for a,v in enumerate(values) if v == minimum])
        record = case.cost(state), tuple(state)
        if best is None or record < best:
            best = record
    if best is None:
        raise ValueError("need at least one reference start")
    return best


def wilson(hits: int, starts: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if not 0 <= hits <= starts or starts == 0 or z <= 0:
        raise ValueError("invalid binomial interval inputs")
    p = hits / starts
    center = p + z*z/(2*starts)
    width = z * math.sqrt((p*(1-p) + z*z/(4*starts))/starts)
    normalizer = 1 + z*z/starts
    lower = 0.0 if hits == 0 else max(0.0, (center-width)/normalizer)
    upper = 1.0 if hits == starts else min(1.0, (center+width)/normalizer)
    return lower, upper


def restarts_for(p: float, miss: float = 0.001) -> int | None:
    if not (0 <= p <= 1 and 0 < miss < 1):
        raise ValueError("invalid probability")
    if p == 0:
        return None
    return 1 if p == 1 else math.ceil(math.log(miss) / math.log1p(-p))


def power_rails(line: str) -> dict[str, float]:
    import re
    pattern = r"\b((?:VDD[A-Z0-9_]+)|VIN_SYS_5V0)\s+(\d+)(?:mW)?/\d+(?:mW)?\b"
    return {name: int(raw) / 1000 for name, raw in re.findall(pattern, line)}


def load_cuda(build_dir: Path, nvcc: str = "/usr/local/cuda/bin/nvcc"):
    source = build_dir / "potts_measure.cu"
    target = build_dir / "potts_measure.so"
    source.write_text(CUDA_SOURCE, encoding="utf-8")
    subprocess.run([nvcc, "-std=c++17", "-O3", "-arch=sm_87", "--shared", "-Xcompiler",
                    "-fPIC", str(source), "-o", str(target)], check=True)
    return open_cuda(target)


def open_cuda(target: Path):
    library = ct.CDLL(str(target))
    int16_ptr = ct.POINTER(ct.c_short)
    library.run_potts.argtypes = [
        int16_ptr, int16_ptr, int16_ptr, int16_ptr,
        *([ct.c_int] * 7), ct.c_float, ct.c_ulonglong, ct.c_int,
        int16_ptr, ct.POINTER(ct.c_int), ct.POINTER(ct.c_float),
    ]
    library.run_potts.restype = ct.c_int
    library.potts_cuda_error.argtypes = [ct.c_int]
    library.potts_cuda_error.restype = ct.c_char_p
    return library


def measure(library, case: Instance, starts: int, sweeps: int, replicas: int, temp: float,
            run_seed: int, interval_ms: int = 100, *, threshold: int = 0,
            reference_state: tuple[int, ...] | None = None, reference_prepare_s: float = 0) -> dict:
    if not (starts > 0 and sweeps > 0 and replicas in (1, 4) and temp > 0 and interval_ms >= 20):
        raise ValueError("invalid benchmark controls")
    if reference_state is not None and case.cost(reference_state) != threshold:
        raise ValueError("reference witness disagrees with the frozen threshold")
    witness = (ct.c_short * (starts * case.n))()
    hits = (ct.c_int * starts)()
    device_ms = ct.c_float()
    inputs = [(ct.c_short * len(a)).from_buffer(a) for a in
              (case.unary, case.links, case.pairs, case.compact)]
    tegrastats = shutil.which("tegrastats")
    proc = None
    samples: list[tuple[float, dict[str, float]]] = []
    if tegrastats:
        proc = subprocess.Popen([tegrastats, "--interval", str(interval_ms)], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True)

        def read():
            for line in proc.stdout:
                values = power_rails(line)
                if values:
                    samples.append((time.perf_counter(), values))

        thread = threading.Thread(target=read, daemon=True)
        thread.start()
    started = time.perf_counter()
    try:
        status = library.run_potts(
            *inputs, case.n, case.k, case.degree, int(case.dense), replicas, sweeps, threshold, temp,
            run_seed, starts, witness, hits, ct.byref(device_ms),
        )
        completed = time.perf_counter()
        if status:
            raise RuntimeError(library.potts_cuda_error(status).decode())
    finally:
        if proc:
            proc.terminate()
            proc.wait(timeout=2)
            thread.join(timeout=2)
    checks = []
    unique_verified_ids = set()
    for i, hit in enumerate(hits):
        state = witness[i * case.n:(i + 1) * case.n]
        score = case.cost(state)
        if not 0 <= hit <= sweeps or (hit > 0) != (score <= threshold):
            raise RuntimeError(f"CPU verifier disagrees on chain {i}: hit={hit}, energy={score}")
        checks.append(score)
        if hit:
            unique_verified_ids.add(tuple(state))
    count = sum(h > 0 for h in hits)
    verified = time.perf_counter()
    active = [row for ts, row in samples if started <= ts <= completed]
    keys = set.intersection(*(set(row) for row in active)) if active else set()
    avg_w = {key: math.fsum(row[key] for row in active) / len(active) for key in sorted(keys)}
    run_s = completed - started
    low, high = wilson(count, starts)
    return {
        "n": case.n, "k": case.k, "case_seed": case.seed, "case_sha256": case.digest(),
        "family": f"{case.objective}-" + ("dense" if case.dense else "scalar-equality"),
        "qualifying_energy_threshold": threshold,
        "verified_reference_state": reference_state,
        "reference_cutoff_preparation_s": reference_prepare_s,
        "unique_proven_target_energy": 0 if case.objective == "planted" else None, "sampler": "gibbs" if replicas == 1 else "parallel-tempering",
        "replicas": replicas, "sweeps": sweeps, "temperature_energy_units": temp,
        "run_seed": run_seed, "independent_starts": starts, "verified_hits": count,
        "verified_unique_targets": len(unique_verified_ids), "hit_probability": count/starts,
        "wilson_95": (low, high), "restarts_at_point_p_for_miss_0p001": restarts_for(count/starts),
        "restarts_at_lower_p_for_miss_0p001": restarts_for(low),
        "first_hit_sweeps": [hit for hit in hits if hit],
        "best_verified_witness_energy": min(checks), "cuda_event_s": device_ms.value / 1000,
        "alloc_copy_kernel_and_output_seconds": run_s, "including_cpu_verification_seconds": verified-started,
        "tegrastats_samples": len(active), "mean_module_rail_watts": avg_w,
        "module_rail_joules_estimate": {rail: p * run_s for rail, p in avg_w.items()},
        "energy_boundary": "tegrastats named module rails; carrier, PSU losses and wall power unmeasured",
        "cuda_source_sha256": sha256(CUDA_SOURCE.encode()).hexdigest(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=(96, 128))
    parser.add_argument("--categories", nargs="+", type=int, default=(64, 256))
    parser.add_argument("--case-seeds", nargs="+", type=int, default=(7, 31, 109))
    parser.add_argument("--objective", choices=("planted", "signed"), default="planted")
    parser.add_argument("--starts", type=int, default=1024)
    parser.add_argument("--sweeps", type=int, default=128)
    parser.add_argument("--temperature", type=float, default=3.0)
    parser.add_argument("--run-seed", type=int, default=20261226)
    parser.add_argument("--replicas", nargs="+", type=int, choices=(1, 4), default=(1, 4))
    parser.add_argument("--compile-only", action="store_true")
    parser.add_argument("--save-library", type=Path, help="save a compile-only binary")
    parser.add_argument("--use-library", type=Path, help="reuse a locally compiled library")
    parser.add_argument("--nvcc", default="/usr/local/cuda/bin/nvcc")
    args = parser.parse_args()
    from itertools import product
    with tempfile.TemporaryDirectory(prefix="tri6b-cuda-potts-") as tmp:
        library = (open_cuda(args.use_library) if args.use_library
                   else load_cuda(Path(tmp), args.nvcc))
        if args.compile_only:
            if args.save_library:
                shutil.copy2(Path(tmp) / "potts_measure.so", args.save_library)
            return
        print(json.dumps({"record": "run", "host": os.uname().machine,
                          "objective": args.objective,
                          "cuda_source_sha256": sha256(CUDA_SOURCE.encode()).hexdigest(),
                          "library_sha256": sha256(args.use_library.read_bytes()).hexdigest()
                          if args.use_library else sha256((Path(tmp) / "potts_measure.so").read_bytes()).hexdigest(),
                          "runtime_metadata": subprocess.check_output(
                              [args.nvcc, "--version"], text=True).splitlines()[-2:]}), flush=True)
        for n, k, seed, dense in product(args.sizes, args.categories, args.case_seeds, (False, True)):
            if args.objective == "signed":
                prep_start = time.perf_counter()
                case = frustrated_instance(n, k, seed, dense)
                threshold, state = reference_threshold(case)
                prepare_s = time.perf_counter() - prep_start
            else:
                case = instance(n, k, seed, dense)
                threshold, state, prepare_s = 0, case.planted, 0
            for replicas in args.replicas:
                row = measure(library, case, args.starts, args.sweeps, replicas, args.temperature,
                              args.run_seed + seed, threshold=threshold, reference_state=state,
                              reference_prepare_s=prepare_s)
                print(json.dumps(row, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
