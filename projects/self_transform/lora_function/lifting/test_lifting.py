"""Self-tests, 3-process clean-undo verification, switching study, and BF16 design study for STTL v3."""
from array import array
import ast
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import tracemalloc

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import lifting as lf
import switch_study as sw


def require(cond, msg):
    if not cond:
        raise AssertionError(msg)


def expect_raises(exc_type, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc_type:
        return
    raise AssertionError(f'expected {exc_type.__name__} from {fn.__name__}')


def _make_sample_site(op_name, rows, cols, seed=3):
    rng = random.Random(seed)
    half = cols // 2
    if op_name in lf.LIFTING_OPS:
        mk_ch = lambda: dict(
            a=0.004,
            w_local=0.4,
            c=(0.0 if op_name.endswith('_odd') else 0.35),
            u=[rng.gauss(0.0, 0.5) for _ in range(rows)],
            p=[rng.gauss(0.0, 0.5) for _ in range(half)],
        )
        return dict(site_id=0, rows=rows, cols=cols, sigma=0.05, step1=[mk_ch()], step2=[mk_ch()])
    if op_name in lf.FREE_PHASE_OPS:
        return dict(
            site_id=0, rows=rows, cols=cols,
            terms=[dict(a=0.004, c=0.2, r=[rng.gauss(0.0, 0.4) for _ in range(rows)], g=[rng.gauss(0.0, 0.4) for _ in range(cols)])],
        )
    if op_name == 'translation':
        return dict(
            site_id=0, rows=rows, cols=cols,
            terms=[dict(gain=0.003, r=[rng.gauss(0.0, 0.5) for _ in range(rows)], g=[rng.gauss(0.0, 0.5) for _ in range(cols)])],
        )
    if op_name == 'rotation':
        return dict(
            site_id=0, rows=rows, cols=cols,
            angle_scale=0.15,
            alpha=[rng.uniform(-0.8, 0.8) for _ in range(rows)],
            beta=[rng.uniform(-0.8, 0.8) for _ in range(half)],
        )
    if op_name == 'lora':
        return dict(
            site_id=0, rows=rows, cols=cols,
            terms=[dict(gain=0.004, u=[rng.gauss(0.0, 0.5) for _ in range(rows)], v=[rng.gauss(0.0, 0.5) for _ in range(cols)])],
        )
    raise ValueError(op_name)


def test_1_exact_bijection_int_and_float32_and_composition():
    """Verify bit-exact 1:1 bijection on int16 and float32 (-0.0 & off-grid preserved) for all ops, bit widths, and phase_shift."""
    rng = random.Random(101)
    rows, cols = 16, 20

    for op_name in lf.LUT_OPS:
        lut = lf.build_lut(op_name)
        if op_name in lf.SIN_OPS:
            require(len(lut) == lf.LUT_SIZE_SIN and lut[0] == 0 and lut[128] == 0, f'bad sin LUT: {op_name}')
            for i in range(1, lf.LUT_SIZE_SIN // 2):
                require(lut[lf.LUT_SIZE_SIN - i] == -lut[i], f'asymmetric sin LUT at {i}')
        else:
            mid = lf.LUT_SIZE_ODD // 2
            require(len(lut) == lf.LUT_SIZE_ODD and lut[mid] == 0, f'bad odd LUT center: {op_name}')
            for i in range(mid):
                require(lut[lf.LUT_SIZE_ODD - 1 - i] == -lut[i], f'asymmetric LUT at {i}')
        require(lf.lut_lookup(op_name, lut, 0.0) == 0, f'lut(0.0) != 0 for {op_name}')

    f32_orig = lf.float32_matrix_from_rows([
        [lf.float32_round(lf.round_half_even(rng.gauss(0.0, 0.05) * lf.GRID) / lf.GRID) for _ in range(cols)]
        for _ in range(rows)
    ])
    f32_orig[0][0] = -0.0
    f32_orig[1][3] = 2.0 ** -30
    f32_orig[2][4] = 2.5
    fp_f32_orig = lf.fingerprint_float32_matrix(f32_orig)

    int_orig = [[rng.randint(-4000, 4000) for _ in range(cols)] for _ in range(rows)]
    fp_int_orig = lf.fingerprint_int_matrix(int_orig)

    for op_name in lf.OP_NAME_TO_ID:
        for bits in (1, 2, 4, 8):
            site = _make_sample_site(op_name, rows, cols, seed=10 + bits)
            ph = (math.pi / 2.0) if op_name == 'free_phase_sin' else 0.0
            blob = lf.pack_packet(op_name, bits, [site], grid_mode='float32', phase_shift=ph)
            expected_len = lf.estimate_packet_bytes(op_name, [(rows, cols)], 1, bits)
            require(len(blob) == expected_len, f'byte count mismatch for {op_name}/{bits}: {len(blob)} != {expected_len}')
            pkt = lf.unpack_packet(blob)

            w_f32 = lf.clone_float32_matrix(f32_orig)
            fwd = lf.apply_packet({0: w_f32}, pkt, 1)
            require(fwd['skipped_pairs'] == 3 and fwd['moved'] > 0, f'expected 3 skipped & moved>0 for {op_name}/{bits}: {fwd}')
            require(lf.is_neg_zero(w_f32[0][0]), f'-0.0 sign bit clobbered by {op_name}/{bits}')
            require(lf.fingerprint_float32_matrix(w_f32) != fp_f32_orig, f'{op_name}/{bits} did not move weights')
            lf.apply_packet({0: w_f32}, pkt, -1)
            require(lf.fingerprint_float32_matrix(w_f32) == fp_f32_orig, f'float32 undo failed for {op_name}/{bits}')

            site_int = dict(site)
            if op_name in lf.LIFTING_OPS:
                site_int = dict(site_int, sigma=1.0)
            blob_i = lf.pack_packet(op_name, bits, [site_int], grid_mode='int', scale_factor=2048.0, phase_shift=ph)
            pkt_i = lf.unpack_packet(blob_i)
            w_int = lf.clone_int_matrix(int_orig)
            fwd_i = lf.apply_packet({0: w_int}, pkt_i, 1, qmin=-32767, qmax=32767)
            require(fwd_i['skipped_pairs'] == 0 and fwd_i['moved'] > 0, f'int grid skipped or no-op for {op_name}/{bits}: {fwd_i}')
            lf.apply_packet({0: w_int}, pkt_i, -1, qmin=-32767, qmax=32767)
            require(lf.fingerprint_int_matrix(w_int) == fp_int_orig, f'int16 undo failed for {op_name}/{bits}')

    pkt_a = lf.unpack_packet(lf.pack_packet('lifting_sin_odd', 4, [_make_sample_site('lifting_sin_odd', rows, cols, seed=31)], grid_mode='float32'))
    pkt_b = lf.unpack_packet(lf.pack_packet('lora', 4, [_make_sample_site('lora', rows, cols, seed=32)], grid_mode='float32'))
    for first, second in ((pkt_a, pkt_b), (pkt_b, pkt_a)):
        w = lf.clone_float32_matrix(f32_orig)
        lf.apply_packet({0: w}, first, 1)
        fp_mid = lf.fingerprint_float32_matrix(w)
        lf.apply_packet({0: w}, second, 1)
        lf.apply_packet({0: w}, second, -1)
        require(lf.fingerprint_float32_matrix(w) == fp_mid, 'composition partial undo mismatch')
        lf.apply_packet({0: w}, first, -1)
        require(lf.fingerprint_float32_matrix(w) == fp_f32_orig, 'composition full undo mismatch')

    print('PASS test_1_exact_bijection_int_and_float32_and_composition')


def test_2_strict_overflow_rejection_no_clipping_and_atomic_rollback():
    """Verify overflow is strictly rejected (never clipped) for weights, LUT domain, rotation angles, mode mismatch, and rollback."""
    rows, cols = 8, 8
    w_small = [[100] * cols for _ in range(rows)]
    fp_before = lf.fingerprint_int_matrix(w_small)
    big_site = _make_sample_site('lifting_sin', rows, cols, seed=5)
    big_site['step1'][0]['a'] = 500.0
    pkt_big = lf.unpack_packet(lf.pack_packet('lifting_sin', 8, [big_site], grid_mode='int', scale_factor=10.0))
    expect_raises(OverflowError, lf.apply_packet, {0: w_small}, pkt_big, 1, qmin=-127, qmax=127)
    require(lf.fingerprint_int_matrix(w_small) == fp_before, 'overflow partially mutated matrix')

    m0 = [[10] * cols for _ in range(rows)]
    m1 = [[125] * cols for _ in range(rows)]
    fp_m0, fp_m1 = lf.fingerprint_int_matrix(m0), lf.fingerprint_int_matrix(m1)
    s0 = _make_sample_site('lifting_sin', rows, cols, seed=6)
    s1 = _make_sample_site('lifting_sin', rows, cols, seed=7)
    s0['site_id'], s1['site_id'] = 0, 1
    s0['step1'][0]['a'], s1['step1'][0]['a'] = 0.5, 500.0
    pkt_2 = lf.unpack_packet(lf.pack_packet('lifting_sin', 8, [s0, s1], grid_mode='int', scale_factor=10.0))
    expect_raises(OverflowError, lf.apply_packet, {0: m0, 1: m1}, pkt_2, 1, qmin=-127, qmax=127)
    require(lf.fingerprint_int_matrix(m0) == fp_m0 and lf.fingerprint_int_matrix(m1) == fp_m1, 'multi-matrix atomic rollback failed')

    tanh_site = _make_sample_site('lifting_tanh', rows, cols, seed=8)
    tanh_site['step1'][0]['c'] = 12.0
    pkt_t = lf.unpack_packet(lf.pack_packet('lifting_tanh', 8, [tanh_site], grid_mode='int', scale_factor=10.0))
    w_ok = [[10] * cols for _ in range(rows)]
    expect_raises(OverflowError, lf.apply_packet, {0: w_ok}, pkt_t, 1, qmin=-10000, qmax=10000)

    rot_site = dict(site_id=0, rows=rows, cols=cols, angle_scale=1.2, alpha=[1.0] * rows, beta=[1.0] * (cols // 2))
    pkt_r = lf.unpack_packet(lf.pack_packet('rotation', 8, [rot_site], grid_mode='int', scale_factor=1.0))
    expect_raises(OverflowError, lf.apply_packet, {0: w_ok}, pkt_r, 1, qmin=-10000, qmax=10000)

    # Strict grid_mode mismatch check.
    pkt_bf = lf.unpack_packet(lf.pack_packet('lora', 4, [_make_sample_site('lora', rows, cols)], grid_mode='bf16_ulp', dither=True))
    expect_raises(ValueError, lf.apply_packet_float32, {0: w_ok}, pkt_bf, 1)

    raw = bytearray(lf.pack_packet('lifting_atan_odd', 4, [_make_sample_site('lifting_atan_odd', rows, cols, seed=9)]))
    raw[24] ^= 1
    expect_raises(ValueError, lf.unpack_packet, bytes(raw))

    print('PASS test_2_strict_overflow_rejection_no_clipping_and_atomic_rollback')


def test_3_anti_flatness_odd_lifting_on_grid():
    """Verify strict-odd lifting (_odd, c=0) on ON-GRID weights gives 0 moved when u=p=w_local=0, and moves when nonzero."""
    rows, cols = 8, 8
    on_grid_val = lf.float32_round(lf.round_half_even(0.05 * lf.GRID) / lf.GRID)
    w = lf.float32_matrix_from_rows([[on_grid_val] * cols for _ in range(rows)])
    fp0 = lf.fingerprint_float32_matrix(w)
    for op_name in ('lifting_sin_odd', 'lifting_tanh_odd', 'lifting_atan_odd'):
        for bits in (1, 2, 4, 8):
            site = _make_sample_site(op_name, rows, cols, seed=12)
            for half_list in (site['step1'], site['step2']):
                half_list[0]['u'] = [0.0] * rows
                half_list[0]['p'] = [0.0] * (cols // 2)
                half_list[0]['w_local'] = 0.0
                half_list[0]['c'] = 1.234
            pkt = lf.unpack_packet(lf.pack_packet(op_name, bits, [site], grid_mode='float32'))
            require(pkt['sites'][0]['step1'][0]['c'] == 0.0 and pkt['sites'][0]['step2'][0]['c'] == 0.0, 'odd c not zeroed')
            res = lf.apply_packet({0: w}, pkt, 1)
            require(res['skipped_pairs'] == 0 and res['moved'] == 0 and lf.fingerprint_float32_matrix(w) == fp0,
                    f'{op_name}/{bits} failed strict-odd zero test: {res}')
        w2 = lf.clone_float32_matrix(w)
        pkt_nz = lf.unpack_packet(lf.pack_packet(op_name, 4, [_make_sample_site(op_name, rows, cols, seed=12)], grid_mode='float32'))
        res_nz = lf.apply_packet({0: w2}, pkt_nz, 1)
        require(res_nz['skipped_pairs'] == 0 and res_nz['moved'] > 0, f'{op_name} did not move on-grid weights')
    print('PASS test_3_anti_flatness_odd_lifting_on_grid')


def test_4_two_adapter_switching_study():
    """Verify all three two-adapter switching cases (ordinary LoRA targets) with both payload and total bytes."""
    c1 = sw.run_case_1_single_layer_oblique()
    c2 = sw.run_case_2_single_layer_overlapping()
    c3 = sw.run_case_3_two_layer_model_tanh()
    tbl = sw.inkling_120_matrix_byte_table()

    print('--- CASE 1: Single linear layer, 35-deg oblique subspaces (toy payload + total bytes) ---')
    for k, v in c1.items():
        print(f"  {k:28s} {v['mode']:16s} pay={v['payload_bytes']:3d}B tot={v['total_bytes']:3d}B mean={v['val_mean_err']:.4f} (t1={v['val_t1_err']:.4f}, t2={v['val_t2_err']:.4f})")

    print('--- CASE 2: Single linear layer, 100% overlapping content + 1D cue (toy payload + total bytes) ---')
    for k, v in c2.items():
        print(f"  {k:28s} {v['mode']:28s} pay={v['payload_bytes']:3d}B tot={v['total_bytes']:3d}B mean={v['val_mean_err']:.4f} (t1={v['val_t1_err']:.4f}, t2={v['val_t2_err']:.4f})")

    print('--- CASE 3: Two-layer nonlinear block y = W2 * tanh(W1 * x), shared content + cue ---')
    for k, v in c3.items():
        print(f"  {k:30s} pay={v['payload_bytes']:3d}B tot={v['total_bytes']:3d}B mean={v['val_mean_err']:.4f} (t1={v['val_t1_err']:.4f}, t2={v['val_t2_err']:.4f})")

    print('--- EXACT 120-MATRIX INKLING #3 BYTE TABLE (STTL v3) ---')
    for label, nbytes, note in tbl:
        print(f'  {label:50s} {nbytes:9,d} B ({nbytes / 1024.0:6.1f} KB)  {note}')

    require(c1['oblique_lora_r4b4']['total_bytes'] == c1['plain_sum_r4b4']['total_bytes'], 'oblique must match plain sum bytes')
    require(c1['oblique_lora_r4b4']['val_mean_err'] < c1['plain_sum_r4b4']['val_mean_err'] * 0.3, 'oblique must slash plain-sum cross-talk')
    require(c1['oblique_lora_r4b4']['val_mean_err'] < c1['lifting_tanh_odd_c2b4']['val_mean_err'], 'oblique linear must beat static lifting_tanh')
    require(c1['oblique_lora_r4b4']['val_mean_err'] < c1['phase_knob_sin_c2b4']['val_mean_err'], 'oblique linear must beat phase knob')
    require(c1['swap_two_cuts_r2b2']['total_bytes'] < c1['phase_knob_sin_c2b4']['total_bytes'], 'two r2b2 cuts must be < phase-knob total bytes')
    require(c1['swap_two_cuts_r2b2']['val_mean_err'] < c1['phase_knob_sin_c2b4']['val_mean_err'] * 0.7, 'two r2b2 cuts must beat phase-knob sin')
    require(c1['swap_two_cuts_r2b4']['val_mean_err'] < 0.05, f'swap_two_cuts failed Case 1: {c1["swap_two_cuts_r2b4"]}')

    # Case 2: half-sum and regularized oblique LoRA both reach ~0.49-0.55 static error; swap & runtime gate < 0.05.
    require(0.40 < c2['half_sum_r4b4']['val_mean_err'] < 0.60, f'unexpected half_sum error: {c2["half_sum_r4b4"]}')
    require(0.40 < c2['oblique_lora_r4b4']['val_mean_err'] < 0.60, f'oblique overfit Case 2: {c2["oblique_lora_r4b4"]}')
    require(c2['swap_two_cuts_r2b2']['val_mean_err'] < c2['phase_knob_sin_c2b4']['val_mean_err'] * 0.5, 'two r2b2 cuts must beat phase-knob sin in Case 2')
    require(c2['runtime_tanh_gate_hook']['val_mean_err'] < 0.05, f'runtime gate failed: {c2["runtime_tanh_gate_hook"]}')
    require(c2['swap_two_cuts_r2b4']['val_mean_err'] < 0.05, f'swap_two_cuts failed: {c2["swap_two_cuts_r2b4"]}')
    require(c2['runtime_tanh_gate_hook']['total_bytes'] > c2['swap_two_cuts_r2b4']['total_bytes'], 'runtime gate must cost more bytes than two cuts')

    require(c3['plain_sum_2layer_lora']['val_mean_err'] > 0.50, f'plain sum should fail Case 3: {c3["plain_sum_2layer_lora"]}')
    require(c3['model_tanh_routed_2layer_lora']['val_mean_err'] < 0.15, f'2-layer model-tanh route failed: {c3["model_tanh_routed_2layer_lora"]}')

    print('PASS test_4_two_adapter_switching_study')


def test_5_no_asserts_and_stdlib_only():
    """Verify lifting.py and switch_study.py have zero asserts and pure stdlib imports (torch optional inside function)."""
    stdlib = getattr(sys, 'stdlib_module_names', None)
    for fname in ('lifting.py', 'switch_study.py'):
        src = (HERE / fname).read_text(encoding='utf-8')
        tree = ast.parse(src, filename=fname)
        asserts = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Assert)]
        require(not asserts, f'{fname} contains assert on lines {asserts}')
        if stdlib is not None:
            allowed = set(stdlib) | {'lifting', 'torch'}
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        require(alias.name.split('.')[0] in allowed, f'non-stdlib import in {fname}: {alias.name}')
                elif isinstance(node, ast.ImportFrom) and node.module:
                    require(node.module.split('.')[0] in allowed, f'non-stdlib import in {fname}: {node.module}')
    print('PASS test_5_no_asserts_and_stdlib_only')


def test_6_bf16_ulp_bijection_matched_control_and_peak_memory():
    """Verify BF16 ULP bijection, 1B's matched neighbour-hash control, measured span energy, and pure-Python peak RAM."""
    rng = random.Random(202)
    rows, cols = 12, 16
    mat_orig = lf.bf16_matrix_from_f32_rows([[rng.gauss(0.0, 0.04) for _ in range(cols)] for _ in range(rows)])
    mat_orig[0][0] = 0x8000
    mat_orig[1][3] = 0x7F80
    mat_orig[2][4] = 0x7FC0
    fp_orig = lf.fingerprint_bf16_matrix(mat_orig)

    for op_name in lf.OP_NAME_TO_ID:
        for use_dither in (False, True):
            site = _make_sample_site(op_name, rows, cols, seed=40)
            if op_name in lf.LIFTING_OPS:
                site = dict(site, sigma=16000.0)
                for hl in (site['step1'], site['step2']):
                    hl[0]['a'] = 4.0
            elif op_name in lf.FREE_PHASE_OPS:
                site['terms'][0]['a'] = 4.0
            elif op_name in ('translation', 'lora'):
                site['terms'][0]['gain'] = 4.0
            blob = lf.pack_packet(op_name, 4, [site], grid_mode='bf16_ulp', dither=use_dither, scale_factor=1.0)
            pkt = lf.unpack_packet(blob)
            work = lf.clone_bf16_matrix(mat_orig)
            fwd = lf.apply_packet({0: work}, pkt, 1)
            require(fwd['skipped_pairs'] == 3 and fwd['moved'] > 0, f'BF16 ULP skipped/no-op for {op_name}/{use_dither}: {fwd}')
            require(work[0][0] == 0x8000 and work[1][3] == 0x7F80 and work[2][4] == 0x7FC0, f'special BF16 bit clobbered by {op_name}')
            require(lf.fingerprint_bf16_matrix(work) != fp_orig, f'BF16 ULP did not move weights for {op_name}')
            lf.apply_packet({0: work}, pkt, -1)
            require(lf.fingerprint_bf16_matrix(work) == fp_orig, f'BF16 ULP undo failed for {op_name}/{use_dither}')

    w_edge = lf.bf16_matrix_from_f32_rows([[0.0] * 4 for _ in range(4)])
    w_edge[0][0] = 0x7F7F
    fp_edge = lf.fingerprint_bf16_matrix(w_edge)
    pkt_ov = lf.unpack_packet(lf.pack_packet(
        'lora', 4, [dict(site_id=0, rows=4, cols=4, terms=[dict(gain=10.0, u=[1.0] * 4, v=[1.0] * 4)])],
        grid_mode='bf16_ulp', dither=False, scale_factor=1.0,
    ))
    expect_raises(OverflowError, lf.apply_packet, {0: w_edge}, pkt_ov, 1)
    require(lf.fingerprint_bf16_matrix(w_edge) == fp_edge, 'BF16 ULP overflow mutated matrix')

    # Measure pure-Python transient peak memory on a 32x2304 BF16 ULP apply via tracemalloc.
    w_bench = lf.bf16_matrix_from_f32_rows([[0.03] * 2304 for _ in range(32)])
    pkt_bench = lf.unpack_packet(lf.pack_packet(
        'lora', 4, [dict(site_id=0, rows=32, cols=2304, terms=[dict(gain=0.3, u=[1.0] * 32, v=[1.0] * 2304)])],
        grid_mode='bf16_ulp', dither=True, scale_factor=1.0,
    ))
    tracemalloc.start()
    lf.apply_packet({0: w_bench}, pkt_bench, 1)
    _, py_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    lf.apply_packet({0: w_bench}, pkt_bench, -1)

    bf = sw.run_bf16_design_study()
    cal = bf['calibration']
    hi_pct = 100.0 * cal['align_hi_span_frac']
    lo_pct = 100.0 * cal['align_lo_span_frac']
    print(
        f"--- BF16 DESIGN STUDY (N={cal['cols']}, roundback={100*cal['roundback_frac']:.1f}%, "
        f"ULP-var={100*cal['ulp_var_floor']:.1f}%, measured span energy={hi_pct:.2f}% / {lo_pct:.2f}%, "
        f"py_peak_32x2304={py_peak / (1024*1024):.2f} MB) ---"
    )
    for k in ('nearest_bf16_r2b4_control', 'bf16_neighbor_hash_r2b4_control', 'bf16_ulp_round_r2b4', 'bf16_ulp_dither_r2b4'):
        v = bf[k]
        print(
            f"  {k:32s} mv={100*v['moved_frac']:4.1f}% wrong_undo={v['undo_wrong_weights']:5d} "
            f"Frob={100*v['frob_err']:6.2f}% Out({hi_pct:.1f}%)={100*v['out_align_hi_err']:6.3f}% "
            f"Out({lo_pct:.1f}%)={100*v['out_align_lo_err']:6.3f}% Out(iso)={100*v['out_iso_err']:6.2f}% err/W={v['iso_err_over_stock']:.1e}"
        )

    nbr = bf['bf16_neighbor_hash_r2b4_control']
    dth = bf['bf16_ulp_dither_r2b4']
    require(bf['nearest_bf16_r2b4_control']['undo_wrong_weights'] > 0, 'expected non-reversible BF16 control to fail undo')
    require(nbr['undo_wrong_weights'] > 0, 'expected neighbour-hash control without undo record to fail naive undo')
    # Verify 1B's matched r2b4 neighbour-hash control beats ULP-ordinal dither on ALL FOUR error metrics!
    require(nbr['frob_err'] < dth['frob_err'], 'neighbour-hash control must beat ULP dither on Frob')
    require(nbr['out_align_hi_err'] < dth['out_align_hi_err'], 'neighbour-hash control must beat ULP dither on high-align')
    require(nbr['out_align_lo_err'] < dth['out_align_lo_err'], 'neighbour-hash control must beat ULP dither on low-align')
    require(nbr['out_iso_err'] < dth['out_iso_err'], 'neighbour-hash control must beat ULP dither on iso')
    require(bf['bf16_ulp_round_r2b4']['undo_wrong_weights'] == 0 and dth['undo_wrong_weights'] == 0, 'BF16 ULP undo must be exact')
    print('PASS test_6_bf16_ulp_bijection_matched_control_and_peak_memory')


def test_7_clean_process_three_step_undo_and_1b_counterexample():
    """Verify 3-process put/take/judge undo from a fresh unpack with ZERO manual flags, including 1B's 1x4 counterexample."""
    take_code = (
        "import sys\n"
        "from array import array\n"
        "from pathlib import Path\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import lifting as lf\n"
        "pkt = lf.unpack_packet(Path(sys.argv[2]).read_bytes())\n"
        "site = pkt['sites'][0]\n"
        "rows, cols = site['rows'], site['cols']\n"
        "raw = Path(sys.argv[3]).read_bytes()\n"
        "tc = 'f' if pkt['grid_mode'] == 'float32' else 'H'\n"
        "flat = array(tc)\n"
        "flat.frombytes(raw)\n"
        "mat = [array(tc, flat[i*cols:(i+1)*cols]) for i in range(rows)]\n"
        "lf.apply_packet({0: mat}, pkt, -1)\n"
        "out = bytearray()\n"
        "for r in mat:\n"
        "    out += r.tobytes()\n"
        "Path(sys.argv[4]).write_bytes(bytes(out))\n"
    )

    cases = []
    # (1) 1B's exact counterexample: 1x4 BF16 matrix of ones, lora gain 0.4, dither=True!
    w_1b = lf.bf16_matrix_from_f32_rows([[1.0, 1.0, 1.0, 1.0]])
    blob_1b = lf.pack_packet(
        'lora', 4, [dict(site_id=0, rows=1, cols=4, terms=[dict(gain=0.4, u=[1.0], v=[1.0, 1.0, 1.0, 1.0])])],
        grid_mode='bf16_ulp', dither=True, scale_factor=1.0,
    )
    cases.append(('1b_counterexample_1x4_bf16_dither', w_1b, blob_1b, 'bf16_ulp'))

    # (2) BF16 ULP round (dither=False) + lifting_tanh_odd on BF16 (dither=True)
    rng = random.Random(303)
    w_bf = lf.bf16_matrix_from_f32_rows([[rng.gauss(0.0, 0.04) for _ in range(8)] for _ in range(6)])
    w_bf[0][0] = 0x8000
    blob_bf_rd = lf.pack_packet(
        'lora', 4, [dict(site_id=0, rows=6, cols=8, terms=[dict(gain=2.5, u=[rng.gauss(0, 1) for _ in range(6)], v=[rng.gauss(0, 1) for _ in range(8)])])],
        grid_mode='bf16_ulp', dither=False, scale_factor=1.0,
    )
    cases.append(('bf16_round_6x8', w_bf, blob_bf_rd, 'bf16_ulp'))

    # (3) float32 lifting_tanh_odd
    w_f32 = lf.float32_matrix_from_rows([
        [lf.float32_round(lf.round_half_even(rng.gauss(0.0, 0.04) * lf.GRID) / lf.GRID) for _ in range(8)]
        for _ in range(6)
    ])
    w_f32[0][0] = -0.0
    blob_lift = lf.pack_packet('lifting_tanh_odd', 4, [_make_sample_site('lifting_tanh_odd', 6, 8, seed=77)], grid_mode='float32')
    cases.append(('f32_lifting_tanh_odd', w_f32, blob_lift, 'float32'))

    # (4) float32 free_phase_sin with non-zero phase_shift=pi/2 stored in packet!
    blob_ph = lf.pack_packet(
        'free_phase_sin', 4, [_make_sample_site('free_phase_sin', 6, 8, seed=78)],
        grid_mode='float32', phase_shift=math.pi / 2.0,
    )
    cases.append(('f32_free_phase_sin_pi2', w_f32, blob_ph, 'float32'))

    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        for name, orig_mat, blob, mode in cases:
            pkt = lf.unpack_packet(blob)
            orig_bytes = b''.join(r.tobytes() for r in orig_mat)
            work = lf.clone_bf16_matrix(orig_mat) if mode == 'bf16_ulp' else lf.clone_float32_matrix(orig_mat)
            fwd = lf.apply_packet({0: work}, pkt, 1)
            require(fwd['moved'] > 0, f'clean-process test {name} did not move weights')
            edited_bytes = b''.join(r.tobytes() for r in work)
            require(edited_bytes != orig_bytes, f'clean-process test {name} edited bytes == orig')

            p_blob = tdir / f'{name}.sttl'
            p_edit = tdir / f'{name}.edit.bin'
            p_undo = tdir / f'{name}.undo.bin'
            p_blob.write_bytes(blob)
            p_edit.write_bytes(edited_bytes)

            # Fresh clean subprocess: sees ONLY p_blob and p_edit, ZERO manual mode/dither/phase/scale args!
            proc = subprocess.run(
                [sys.executable, '-B', '-c', take_code, str(HERE), str(p_blob), str(p_edit), str(p_undo)],
                capture_output=True,
                text=True,
                check=False,
            )
            require(proc.returncode == 0, f'clean take subprocess failed for {name}: {proc.stderr}')
            undone_bytes = p_undo.read_bytes()
            require(undone_bytes == orig_bytes, f'clean-process undo mismatch for {name}')

    print('PASS test_7_clean_process_three_step_undo_and_1b_counterexample')


def main():
    test_1_exact_bijection_int_and_float32_and_composition()
    test_2_strict_overflow_rejection_no_clipping_and_atomic_rollback()
    test_3_anti_flatness_odd_lifting_on_grid()
    test_4_two_adapter_switching_study()
    test_5_no_asserts_and_stdlib_only()
    test_6_bf16_ulp_bijection_matched_control_and_peak_memory()
    test_7_clean_process_three_step_undo_and_1b_counterexample()
    print('OK 7/7 tests passed')


if __name__ == '__main__':
    main()
