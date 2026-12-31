import sys, time, torch
torch.set_num_threads(1)
print(sys.executable.split('/')[-3], torch.__version__, torch.cuda.is_available(), torch.cuda.device_count(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')
m = torch.randn(256, 256, device='cuda'); r = m @ m; torch.cuda.synchronize(); print('matmul', bool(torch.isfinite(r).all()), 'agrees with the CPU', torch.allclose(r.cpu(), m.cpu() @ m.cpu(), atol=1e-2))
def f(x): return torch.sin(x) * 0.5 + x.abs().sqrt()
x = torch.randn(64, 256, device='cuda', dtype=torch.bfloat16)
t = time.time(); g = torch.compile(f); y = g(x); torch.cuda.synchronize(); print('compile works', torch.allclose(y.float(), f(x).float(), atol=2e-2), f'{time.time() - t:.1f} s')
