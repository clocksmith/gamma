// Pilot of planted constructions on tuning seeds only (8 truth-stream replicates per cell). Development.
//   node pilot_constructions.mjs > <log>
const core = await import('./core.mjs');
const fams = ['twisted_huber_valley', 'anisotropic_gated_mlp']; const seeds = [1611000, 1613000, 1615000];
const V = {
  T_over: L => [L.initial, core.edit(L.initial, { 45: 4, 46: 4 })],
  T_tiny: L => [L.initial, core.edit(L.initial, { 45: -8, 46: -8 })],
  T_nocap: L => [L.initial, core.edit(L.initial, { 50: 6, 45: 4 })],
  N_badinit: L => [core.edit(L.initial, { 45: 6, 46: 2 }), L.initial],
  N_tinyinit: L => [core.edit(L.initial, { 45: -8, 46: 2 }), L.initial],
};
const rel = (f, e) => (f.loss - e.loss) / f.loss; const m = v => v.reduce((a, b) => a + b, 0) / v.length;
const sd = v => { const u = m(v); return Math.sqrt(v.reduce((a, b) => a + (b - u) ** 2, 0) / (v.length - 1)); };
for (const fam of fams) for (const seed of seeds) {
  const L = core.makeLineage(fam, seed);
  for (const [name, f] of Object.entries(V)) {
    const [E, F] = f(L); const c = {}; 
    for (const k of ['E_reset', 'F_reset', 'E_retain', 'F_retain']) { const [w, s] = k.split('_'); c[k] = [];
      for (let r = 0; r < 8; r += 1) c[k].push(core.cell({ family: fam, seed, target: L.parent, proposer: w === 'E' ? E : F, history: s === 'retain' ? L.history : null, state: s, replicate: r, stream: 'truth' })); }
    const pr = c.F_reset.map((x, i) => rel(x, c.E_reset[i])), pt = c.F_retain.map((x, i) => rel(x, c.E_retain[i]));
    console.log(`${fam.slice(0, 7)} ${seed} ${name.padEnd(11)} pr ${(100 * m(pr)).toFixed(1).padStart(6)} sd ${(100 * sd(pr)).toFixed(1).padStart(5)} | pt ${(100 * m(pt)).toFixed(1).padStart(6)} sd ${(100 * sd(pt)).toFixed(1).padStart(5)}`);
  }
}
