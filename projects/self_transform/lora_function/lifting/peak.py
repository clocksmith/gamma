"""Peak extra memory while one random 3072 x 2304 matrix, the size of Inkling's largest here, is edited. One mode a process, on Linux. usage: peak.py lora|lifting_sin_odd bf16_ulp|float32"""
import resource, sys
import torch as t
import lifting as a1
op, mode = sys.argv[1:]; t.set_num_threads(6); R, C = 3072, 2304; g = t.Generator().manual_seed(0); r = lambda n: t.randn(n, generator=g).tolist()
s = dict(site_id=0, rows=R, cols=C, terms=[dict(gain=1. if mode == 'bf16_ulp' else 1e-5, u=r(R), v=r(C)) for _ in range(2)]) if op == 'lora' else dict(site_id=0, rows=R, cols=C, sigma=16000. if mode == 'bf16_ulp' else .5, step1=[dict(a=1.5 if mode == 'bf16_ulp' else 2e-5, w_local=1., u=r(R), p=r(C//2))], step2=[dict(a=1.5 if mode == 'bf16_ulp' else 2e-5, w_local=1., u=r(R), p=r(C//2))])
p = a1.unpack_packet(a1.pack_packet(op, 4, [s], grid_mode=mode, dither=mode == 'bf16_ulp')); kind = t.bfloat16 if mode == 'bf16_ulp' else t.float32; w = t.empty(R, C, dtype=kind)
for i in range(R): w[i] = (t.randn(C, generator=g)*.03).to(t.bfloat16).to(kind)
small = t.empty(8, C, dtype=kind).copy_(w[:8]); q = dict(p, sites={0: dict(p['sites'][0], rows=8, **({'terms': [dict(x, u=x['u'][:8]) for x in p['sites'][0]['terms']]} if op == 'lora' else {k: [dict(x, u=x['u'][:8], u_codes=x['u_codes'][:8]) for x in p['sites'][0][k]] for k in ('step1', 'step2')}))}); a1.apply_torch_site(small, q, 0, 1)
now = lambda: next(int(x.split()[1]) for x in open('/proc/self/status') if x.startswith('VmRSS'))
at = now(); a1.apply_torch_site(w, p, 0, 1); print(f"{op} {mode}: random matrix {w.numel()*w.element_size()/1e6:.1f} MB, peak extra {(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss-at)*1024/1e6:.0f} MB")
