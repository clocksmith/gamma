"""The same Inkling reader on a GPU. Only the expert layer, the cache's room and the loading differ from the CPU's reader.

`packed` multiplies the packed weights directly, as expert.c does. Up to eight tokens that chose the same expert are multiplied in one reading
of its weights, so a step over many questions costs little more than a step over one. `mixture` gives the same sums in plain PyTorch. It is
slow, and serves as the check and where gradients are needed.
"""
import ctypes
import hashlib
import json
from pathlib import Path

import torch

import cpu
import passes
from common import check
from long import Long

TOGETHER = 8  # experts unpacked at a time
GROW = 128  # positions added to every lane when one is full


def unpack(data, scale, outer):
    """Packed weights of some experts, (experts, outputs, bytes), as floats. `outer` is None for the 8-bit blocks.

    Four bits hold a sign, two exponent bits and one fraction bit. Moved to those places in a half float they read as the value times 2^-14,
    also below the smallest normal number, so no table is needed. A scale covers 16 inputs, or 32 in the 8-bit blocks, where it is a power of 2.
    """
    if outer is None:
        wide = data.view(torch.float8_e4m3fn).float()
        steps = torch.ldexp(torch.ones_like(scale, dtype=torch.float), scale.int() - 127)
    else:
        pair = torch.stack([data & 15, data >> 4], -1).short()
        wide = (((pair & 8) << 12) | ((pair & 7) << 9)).view(torch.float16).float()
        steps = scale.view(torch.float8_e4m3fn).float() * (outer.view(-1, 1, 1) * 2.**14)
    experts, outputs, count = scale.shape
    return (wide.reshape(experts, outputs, count, -1) * steps.unsqueeze(-1)).view(experts, outputs, -1)


def mixture(x, ids, weight, up, down):
    """The sum over each token's chosen experts. `up` and `down` give the unpacked weights of the experts they are asked for."""
    chosen = ids.shape[1]
    route = ids.reshape(-1).argsort(stable=True)
    count = torch.bincount(ids.reshape(-1))
    used = count.nonzero().view(-1)
    begin = (count.cumsum(0) - count)[used]
    size = count[used]
    size, order = size.sort(stable=True)  # experts with about as many tokens go together, so that little is padded
    used, begin, each = used[order], begin[order], x.new_zeros(len(route), x.shape[1])
    for part in range(0, len(used), TOGETHER):
        e, b, s = (v[part:part + TOGETHER] for v in (used, begin, size))
        slot = torch.arange(int(s[-1]), device=x.device)
        real = slot < s[:, None]
        at = route[(b[:, None] + slot).clamp(max=len(route) - 1)]
        both = torch.bmm(x[at // chosen], up(e).transpose(1, 2))
        g, u = both[..., ::2], both[..., 1::2]
        h = 4 * (g / 4).tanh() * g.sigmoid() * 25 * (u / 25).tanh()
        y = torch.bmm(h, down(e).transpose(1, 2)) * weight.reshape(-1)[at].unsqueeze(-1)
        each = each.index_put((at[real],), y[real])  # every place is written once, so the sum below has one order and repeats exactly
    return each.view(len(x), chosen, -1).sum(1)


KERNEL = """
#define TOKENS 8
static inline __device__ float e4m3(unsigned b) {
    unsigned a = b & 127u;
    float v = a < 8u ? a * 0x1p-9f : __uint_as_float((a << 20) + (120u << 23));
    return b & 128u ? -v : v;
}
static inline __device__ float e2m1(unsigned v) {  // four bits, by way of a half float: the value times 2^-14
    union { unsigned short bits; _Float16 half; } u;
    u.bits = (unsigned short)(((v & 7u) << 9) | ((v & 8u) << 12));
    return (float)u.half;
}
// One group of 64 threads makes 64 outputs of one task, which is an expert and up to eight inputs. `from` and `to` are rows of x and out.
extern "C" __global__ void experts(const float* x, float* out, const unsigned char* data, const unsigned char* scales, const float* outer,
                                   const int* expert, const int* from, const int* to, int cols, int rows, int four) {
    const int groups = rows / 64, task = blockIdx.x / groups, row = (blockIdx.x % groups) * 64 + threadIdx.x;
    const long at = (long)expert[task] * rows + row;
    const float* in[TOKENS];
    float sum[TOKENS];
    for (int t = 0; t < TOKENS; t++) { in[t] = x + (long)from[task * TOKENS + t] * cols; sum[t] = 0; }
    // Each turn takes 64 bytes of weights at once. Taken in smaller pieces, a cache line is lost and fetched again before it is used up.
    const int bytes = four ? cols / 2 : cols;
    const unsigned* p = (const unsigned*)(data + at * bytes);
    const unsigned* s = (const unsigned*)(scales + at * (cols / (four ? 16 : 32)));
    for (int c = 0; c < bytes / 64; c++) {
        unsigned bits[16];
        #pragma unroll
        for (int w = 0; w < 16; w++) bits[w] = p[16 * c + w];
        if (four) {  // 128 inputs, eight scales
            const unsigned size[2] = {s[2 * c], s[2 * c + 1]};
            #pragma unroll
            for (int b = 0; b < 8; b++) {
                float dot[TOKENS] = {0};
                #pragma unroll
                for (int k = 0; k < 16; k++) {
                    const float v = e2m1(bits[2 * b + k / 8] >> (4 * (k % 8)));
                    #pragma unroll
                    for (int t = 0; t < TOKENS; t++) dot[t] += v * in[t][128 * c + 16 * b + k];
                }
                const float scale = e4m3((size[b / 4] >> (8 * (b % 4))) & 255u) * 0x1p14f;
                #pragma unroll
                for (int t = 0; t < TOKENS; t++) sum[t] += dot[t] * scale;
            }
        } else {  // 64 inputs, two scales
            const unsigned size = ((const unsigned short*)s)[c];
            #pragma unroll
            for (int b = 0; b < 2; b++) {
                float dot[TOKENS] = {0};
                #pragma unroll
                for (int k = 0; k < 32; k++) {
                    const float v = e4m3((bits[8 * b + k / 4] >> (8 * (k % 4))) & 255u);
                    #pragma unroll
                    for (int t = 0; t < TOKENS; t++) dot[t] += v * in[t][64 * c + 32 * b + k];
                }
                const float scale = __uint_as_float(((size >> (8 * b)) & 255u) << 23);
                #pragma unroll
                for (int t = 0; t < TOKENS; t++) sum[t] += dot[t] * scale;
            }
        }
    }
    const float last = four ? outer[expert[task]] : 1.f;
    for (int t = 0; t < TOKENS; t++) { const int r = to[task * TOKENS + t]; if (r >= 0) out[(long)r * rows + row] = sum[t] * last; }
}
"""
TOKENS = 8


class Kernel:
    """One function compiled with AMD's runtime compiler, which PyTorch's ROCm build brings along and has already loaded."""
    one = None

    def __init__(self, source, name):
        rtc, self.hip = ctypes.CDLL('libhiprtc.so.7'), ctypes.CDLL('libamdhip64.so.7')
        program, size = ctypes.c_void_p(), ctypes.c_size_t()
        self.ok(rtc.hiprtcCreateProgram(ctypes.byref(program), source.encode(), b'experts.cpp', 0, None, None))
        chip = torch.cuda.get_device_properties(0).gcnArchName
        options = (ctypes.c_char_p * 2)(b'-O3', b'--offload-arch=' + chip.encode())
        if rtc.hiprtcCompileProgram(program, 2, options):
            self.ok(rtc.hiprtcGetProgramLogSize(program, ctypes.byref(size)))
            words = ctypes.create_string_buffer(size.value)
            self.ok(rtc.hiprtcGetProgramLog(program, words))
            raise RuntimeError(words.value.decode())
        self.ok(rtc.hiprtcGetCodeSize(program, ctypes.byref(size)))
        self.code, module, self.call = ctypes.create_string_buffer(size.value), ctypes.c_void_p(), ctypes.c_void_p()
        self.ok(rtc.hiprtcGetCode(program, self.code))
        self.ok(self.hip.hipModuleLoadData(ctypes.byref(module), self.code))
        self.ok(self.hip.hipModuleGetFunction(ctypes.byref(self.call), module, name.encode()))

    @staticmethod
    def ok(code):
        check(code == 0, f'the GPU runtime says {code}')

    def __call__(self, groups, size, args):
        """Every tensor has to be contiguous. The kernel joins PyTorch's own queue, so its order with other work is kept."""
        check(all(a.is_contiguous() and a.is_cuda for a in args if isinstance(a, torch.Tensor)), 'kernel arguments')
        held = [ctypes.c_void_p(a.data_ptr()) if isinstance(a, torch.Tensor) else ctypes.c_int(a) for a in args]
        places = (ctypes.c_void_p * len(held))(*(ctypes.cast(ctypes.byref(a), ctypes.c_void_p) for a in held))
        self.ok(self.hip.hipModuleLaunchKernel(self.call, groups, 1, 1, size, 1, 1, 0, ctypes.c_void_p(torch.cuda.current_stream().cuda_stream), places, None))


def packed(x, ids, weight, up, down):
    """mixture() from the packed banks themselves. Each is data, scales and, in the 4-bit blocks, one factor for each expert."""
    Kernel.one = Kernel.one or Kernel(KERNEL, 'experts')
    chosen, flat = ids.shape[1], ids.reshape(-1)
    route = flat.argsort(stable=True)
    count = torch.bincount(flat, minlength=len(up[0]))
    begin, tasks = count.cumsum(0) - count, (count + TOKENS - 1) // TOKENS
    expert = torch.repeat_interleave(torch.arange(len(count)), tasks)
    part = torch.arange(len(expert)) - (tasks.cumsum(0) - tasks)[expert]
    slot = part[:, None] * TOKENS + torch.arange(TOKENS)
    real = slot < count[expert][:, None]
    at = route[(begin[expert][:, None] + slot).clamp(max=len(route) - 1)]
    to, expert = torch.where(real, at, -1).int().contiguous(), expert.int()

    def times(a, source, bank):
        data, scales, outer = bank
        rows, out = data.shape[1], a.new_empty(len(route), data.shape[1])
        Kernel.one(len(expert) * (rows // 64), 64, [a.contiguous(), out, data, scales, scales if outer is None else outer.contiguous(), expert,
                                                   torch.where(real, source, source[:, :1]).int().contiguous(), to, a.shape[1], rows, int(outer is not None)])
        return out
    both = times(x, at // chosen, up)
    g, u = both[:, ::2], both[:, 1::2]
    h = 4 * (g / 4).tanh() * g.sigmoid() * 25 * (u / 25).tanh()
    return (times(h, at, down).view(len(x), chosen, -1) * weight.unsqueeze(2)).sum(1)


def moe(self, x, w, i):
    scores = torch.sigmoid(x @ w['mlp.gate.weight'].T)
    ids = self.choose(scores + w['mlp.gate.e_score_correction_bias'])
    prob = scores.gather(1, ids)

    def bank(name):
        pre = 'mlp.experts.' + name
        outer = (w[pre + '_amax'] / w[pre + '_outer_scale_denominator']).float().view(-1) if i < 20 else None
        return w[pre], w[pre + '_scale'], outer
    weight, banks = 8 * prob / prob.sum(1, keepdim=True), (bank('gate_up_proj'), bank('down_proj'))
    if x.is_cuda and not (torch.is_grad_enabled() and x.requires_grad):
        return packed(x, ids, weight, *banks)
    return mixture(x, ids, weight, *(lambda e, m=m: unpack(m[0][e], m[1][e], None if m[2] is None else m[2][e]) for m in banks))


def load(path, device):
    """cpu.Model's checks and tensors, each moved to the device as soon as it is read."""
    raw = (path/'manifest.json').read_bytes()
    m, seen = json.loads(raw), json.loads(Path('verified.json').read_text())
    check(hashlib.sha256(raw).hexdigest() == cpu.PIN == seen['sha'] and seen['blake3'] and seen['shards'] == len(m['shards']) == 282, 'checkpoint')
    kinds, out = dict(F32=torch.float32, BF16=torch.bfloat16, U8=torch.uint8, F8_E4M3=torch.uint8), {}
    for key, meta in m['tensors'].items():
        buf, start = torch.empty(meta['size'], dtype=torch.uint8, device='cpu'), 0
        target = memoryview(buf.numpy())
        for span in meta.get('spans', [meta]):
            shard, n = m['shards'][span.get('shardIndex', span.get('shard'))], span['size']
            with (path/shard['filename']).open('rb') as f:
                f.seek(span['offset'])
                check(f.readinto(target[start:start + n]) == n, 'short read')
            start += n
        check(start == len(buf), 'size of ' + key)
        w = buf.view(kinds[meta['dtype']]).view(meta['shape'])
        out[key] = (w.float() if w.dtype == torch.bfloat16 and w.numel() < 100_000_000 else w).to(device)
    return out


class Reader(passes.Folded):
    moe = moe
    visit, follow = 0, None

    def choose(self, score):
        """The eight best experts of each token. `follow` lets a check see them with their scores, and put others in their place."""
        own = torch.argsort(score, descending=True, stable=True)[:, :8]
        self.visit += 1
        return own if self.follow is None else self.follow(self.visit - 1, own, score)

    def read(self, ids, cache=None):
        self.visit = 0
        return super().read(ids, cache)

    def __init__(self, path, device):
        self.d = load(path, device)
        self.device = device
        self.layers = [{k[len(f'model.layers.{i}.'):]: v for k, v in self.d.items() if k.startswith(f'model.layers.{i}.')} for i in range(24)]

    def pinned(self, ids):
        raise RuntimeError('the pinned reader is C code for the CPU: compare with states that device_check.py saved there')


class Wide(Long):
    """The long cache for any number of lanes, with room added as the lanes grow.

    The CPU's limit of twelve lanes is its own. There, memory that is never written costs nothing. On a GPU all of it is taken at once, and
    a lane of 3,782 positions is 1.4 GB.
    """

    def __init__(self, starts, maximum):
        """`starts` holds one reading for each lane, as shared.Opening keeps it: length, kv and history. Lanes may share one."""
        super().__init__(1, maximum)
        self.n, self.rows = len(starts), torch.arange(len(starts))
        self.length = torch.tensor([x.length for x in starts])
        self.room = min(maximum, max(x.length for x in starts) + GROW)
        for s, one in starts[0].kv.items():
            self.kv[s] = one.new_zeros((2, self.n, 8, self.room, 128))
            for j, x in enumerate(starts):
                self.kv[s][:, j, :, :x.length] = x.kv[s][:, 0, :, :x.length]
        self.history = {c: torch.cat([x.history[c] for x in starts]) for c in starts[0].history}

    def step(self, rows):
        super().step(rows)
        if self.current > self.room:
            more = min(self.limit, self.room + GROW) - self.room
            for s, kv in self.kv.items():
                self.kv[s] = torch.nn.functional.pad(kv, (0, 0, 0, more))
            self.room += more
