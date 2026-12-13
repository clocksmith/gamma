/-
  SixBitLean.ForcedBlocks — Machine-checked proofs of:
  - Lemma 0 (`forced_block_parses`): forced-cut splitting under W2
  - Lemma 1 (`wordVec_append`, `parses_inSpan`): position-weighted homomorphism over F_p
  - Generalized DAG-Cut Lemma (`parses_crosses_cut`): covers both single-position branching
    and full in-span DAG-cut branching!

  Zero external dependencies. Zero `sorry`.
-/
import SixBitLean.Spec
import SixBitLean.LinearAlgebra

namespace SixBitLean

/-- Position-weighted character vector `v(w)_j = Σ_{i : w[i] = alpha[j]} b^i mod p`. -/
def wordVec (p b : Nat) (alpha : List Nat) : Word → (Fin alpha.length → Nat)
  | [] => fun _ => 0
  | c :: rest =>
    let tail := wordVec p b alpha rest
    fun j => ((if alpha.get j == c then 1 else 0) + b * tail j) % p

/-- **Lemma 1a (Saarela / Fox-derivative Concatenation Identity)**:
    `v(x ++ y) ≡ v(x) + b^|x| * v(y) (mod p)`. -/
theorem wordVec_append (p b : Nat) (alpha : List Nat) (x y : Word) (j : Fin alpha.length) :
    wordVec p b alpha (x ++ y) j % p =
    (wordVec p b alpha x j + b ^ x.length * wordVec p b alpha y j) % p := by
  induction x with
  | nil =>
    simp [wordVec]
  | cons c rest ih =>
    simp only [List.cons_append, wordVec, List.length_cons]
    rw [Nat.mod_mod]
    rw [Nat.add_mod _ (b * wordVec p b alpha (rest ++ y) j)]
    rw [Nat.mul_mod b (wordVec p b alpha (rest ++ y) j), ih]
    simp only [Nat.mul_mod_mod, Nat.add_mod_mod, Nat.mod_add_mod]
    rw [Nat.add_mod _ (b % p * _), Nat.mod_mul_mod, ← Nat.add_mod, Nat.mul_add]
    have hpow : b * (b ^ rest.length * wordVec p b alpha y j) =
                b ^ (rest.length + 1) * wordVec p b alpha y j := by
      rw [Nat.pow_succ, Nat.mul_comm (b ^ rest.length) b, Nat.mul_assoc]
    rw [hpow, Nat.add_assoc]

/-- **Lemma 1b (Span Containment)**:
    If dictionary `D` parses string `s`, then `wordVec s ∈ InSpanF p (D.map wordVec)`. -/
theorem parses_inSpan (p b : Nat) (alpha : List Nat) (D : List Word) (s : Word)
    (hparse : Parses D s) :
    InSpanF p (D.map (wordVec p b alpha)) (wordVec p b alpha s) := by
  obtain ⟨pieces, hmem, hflat⟩ := hparse
  subst hflat
  induction pieces with
  | nil =>
    simp only [List.flatten_nil]
    exact InSpanF.cong _ _ (fun j => by simp [wordVec]) InSpanF.zero
  | cons x rest ih =>
    simp only [List.flatten_cons]
    have hx : InSpanF p (D.map (wordVec p b alpha)) (wordVec p b alpha x) :=
      InSpanF_mem (List.mem_map.mpr ⟨x, hmem x (List.mem_cons_self ..), rfl⟩)
    have hrest : InSpanF p (D.map (wordVec p b alpha)) (wordVec p b alpha rest.flatten) :=
      ih (fun y hy => hmem y (List.mem_cons_of_mem x hy))
    have hscaled := InSpanF_smul (b ^ x.length) hrest
    have hsum := InSpanF_add hx hscaled
    refine InSpanF.cong _ _ ?_ hsum
    intro j
    rw [wordVec_append p b alpha x rest.flatten j]
    simp only [Nat.add_mod_mod, Nat.mod_mod]

/-- **Generalized DAG-Cut Lemma**:
    If `pieces.flatten = s` and `reach : Nat → Bool` satisfies `reach off = true`
    and `reach (off + s.length) = false`, then some piece `x ∈ pieces` occurs at
    an interval `[i, j)` (`off ≤ i ≤ j ≤ off + s.length`) with `reach i = true`,
    `reach j = false`, and `slice s (i - off) (j - off) = x`. -/
theorem flatten_crosses_cut (pieces : List Word) (reach : Nat → Bool) (off : Nat)
    (h0 : reach off = true) (h1 : reach (off + pieces.flatten.length) = false) :
    ∃ i j x, off ≤ i ∧ i ≤ j ∧ j ≤ off + pieces.flatten.length ∧
      reach i = true ∧ reach j = false ∧ x ∈ pieces ∧
      slice pieces.flatten (i - off) (j - off) = x := by
  induction pieces generalizing off with
  | nil =>
    simp at h1
    rw [h0] at h1
    contradiction
  | cons x rest ih =>
    simp only [List.flatten_cons, List.length_append] at h1 ⊢
    by_cases hr : reach (off + x.length) = false
    · refine ⟨off, off + x.length, x, Nat.le_refl _, Nat.le_add_right _ _, by omega,
              h0, hr, List.mem_cons_self .., ?_⟩
      unfold slice
      have hsub : off + x.length - off - 0 = x.length := by omega
      rw [Nat.sub_self, hsub, List.drop_zero, List.take_left]
    · have hrt : reach (off + x.length) = true := by
        cases h : reach (off + x.length)
        · exact absurd h hr
        · rfl
      have h1' : reach (off + x.length + rest.flatten.length) = false := by
        rwa [Nat.add_assoc]
      obtain ⟨i, j, y, hi, hij, hj, hri, hrj, hymem, hslice⟩ := ih (off + x.length) hrt h1'
      refine ⟨i, j, y, by omega, hij, by omega, hri, hrj, List.mem_cons_of_mem x hymem, ?_⟩
      unfold slice at hslice ⊢
      have hd : i - off = x.length + (i - (off + x.length)) := by omega
      have htake : (j - off) - (i - off) = (j - (off + x.length)) - (i - (off + x.length)) := by omega
      rw [htake, hd, ← List.drop_drop, List.drop_left]
      exact hslice

/-- Specialized DAG-Cut Lemma at `off = 0`:
    If `D` parses `s` and `reach 0 = true` and `reach s.length = false`, then
    there exist `i < j ≤ s.length` with `reach i = true`, `reach j = false`,
    and `slice s i j ∈ D` (for non-empty entries of `D`). -/
theorem parses_crosses_cut (D : List Word) (s : Word) (hparse : Parses D s)
    (hnonempty : ∀ e ∈ D, e.length ≥ 1)
    (reach : Nat → Bool) (h0 : reach 0 = true) (h1 : reach s.length = false) :
    ∃ i j, i < j ∧ j ≤ s.length ∧ reach i = true ∧ reach j = false ∧ slice s i j ∈ D := by
  obtain ⟨pieces, hmem, hflat⟩ := hparse
  subst hflat
  obtain ⟨i, j, x, _, hij, hj, hri, hrj, hxmem, hslice⟩ :=
    flatten_crosses_cut pieces reach 0 h0 (by simpa using h1)
  have hxD : x ∈ D := hmem x hxmem
  have hxlen : x.length ≥ 1 := hnonempty x hxD
  have hlen_eq : (slice pieces.flatten i j).length = j - i := slice_length _ i j hij (by simpa using hj)
  have hlt : i < j := by
    have : (slice pieces.flatten (i - 0) (j - 0)).length = x.length := congrArg List.length hslice
    simp only [Nat.sub_zero] at this
    omega
  refine ⟨i, j, hlt, by simpa using hj, hri, hrj, ?_⟩
  simp only [Nat.sub_zero] at hslice
  rw [hslice]
  exact hxD

/-- Single-position cover corollary: if `D` parses `s` and `pos < s.length`,
    then some `i ≤ pos < j ≤ s.length` has `slice s i j ∈ D`. -/
theorem parses_covers_pos (D : List Word) (s : Word) (hparse : Parses D s)
    (hnonempty : ∀ e ∈ D, e.length ≥ 1)
    (pos : Nat) (hpos : pos < s.length) :
    ∃ i j, i ≤ pos ∧ pos < j ∧ j ≤ s.length ∧ slice s i j ∈ D := by
  let reach : Nat → Bool := fun k => decide (k ≤ pos)
  have h0 : reach 0 = true := by simp [reach]
  have h1 : reach s.length = false := by
    simp [reach]; omega
  obtain ⟨i, j, _, hj, hri, hrj, hin⟩ := parses_crosses_cut D s hparse hnonempty reach h0 h1
  have hi : i ≤ pos := by
    simp [reach] at hri; exact hri
  have hjp : pos < j := by
    simp [reach] at hrj; omega
  exact ⟨i, j, hi, hjp, hj, hin⟩

/-- Substring transitivity: if `sub` occurs in `x` and `x` occurs in `s`, then `sub` occurs in `s`. -/
theorem occursIn_trans {sub x s : Word} (h1 : OccursIn sub x) (h2 : OccursIn x s) :
    OccursIn sub s := by
  obtain ⟨o1, hle1, heq1⟩ := h1
  obtain ⟨o2, hle2, heq2⟩ := h2
  refine ⟨o2 + o1, by omega, ?_⟩
  have hdrop : s.drop (o2 + o1) = (s.drop o2).drop o1 := by
    rw [List.drop_drop]
  have h1' : (((s.drop o2).take x.length).drop o1).take sub.length = sub := by
    rw [heq2, heq1]
  rw [List.drop_take, List.take_take] at h1'
  have hmin : min sub.length (x.length - o1) = sub.length := by omega
  rw [hmin] at h1'
  rw [hdrop]
  exact h1'

/-- If `pieces.flatten = s` and `k` is a boundary not strictly straddled by any piece,
    then `pieces` splits as `p1 ++ p2` with `p1.flatten = s.take k` and `p2.flatten = s.drop k`. -/
theorem flatten_split_at_boundary (pieces : List Word) (k : Nat)
    (hno_cross : ∀ (pre : List Word) (x : Word) (post : List Word),
      pieces = pre ++ x :: post → ¬ (pre.flatten.length < k ∧ k < pre.flatten.length + x.length))
    (hk : k ≤ pieces.flatten.length) :
    ∃ p1 p2 : List Word, pieces = p1 ++ p2 ∧ p1.flatten = pieces.flatten.take k ∧
      p2.flatten = pieces.flatten.drop k := by
  induction pieces generalizing k with
  | nil =>
    simp at hk
    subst hk
    exact ⟨[], [], rfl, rfl, rfl⟩
  | cons x rest ih =>
    by_cases hk0 : k = 0
    · subst hk0
      exact ⟨[], x :: rest, rfl, rfl, rfl⟩
    · have hge : x.length ≤ k := by
        by_cases hlt : k < x.length
        · exfalso
          have := hno_cross [] x rest rfl
          simp at this
          omega
        · omega
      have hno_rest : ∀ (pre : List Word) (y : Word) (post : List Word),
          rest = pre ++ y :: post →
          ¬ (pre.flatten.length < k - x.length ∧ k - x.length < pre.flatten.length + y.length) := by
        intro pre y post hrest
        have := hno_cross (x :: pre) y post (by simp [hrest])
        simp only [List.flatten_cons, List.length_append] at this
        omega
      have hk_rest : k - x.length ≤ rest.flatten.length := by
        simp only [List.flatten_cons, List.length_append] at hk
        omega
      obtain ⟨p1, p2, heq, hp1, hp2⟩ := ih (k - x.length) hno_rest hk_rest
      refine ⟨x :: p1, p2, by simp [heq], ?_, ?_⟩
      · simp only [List.flatten_cons]
        have htake : (x ++ rest.flatten).take k = x ++ rest.flatten.take (k - x.length) := by
          rw [List.take_append]
          have : x.take k = x := List.take_of_length_le hge
          rw [this]
        rw [htake, hp1]
      · simp only [List.flatten_cons]
        have hdrop : (x ++ rest.flatten).drop k = rest.flatten.drop (k - x.length) := by
          rw [List.drop_append]
          have : x.drop k = [] := List.drop_eq_nil_of_le hge
          rw [this, List.nil_append]
        rw [hdrop, hp2]

/-- A bigram `[c1, c2]` is a forced cut in file `pidx` if no other file `j ≠ pidx` contains `[c1, c2]`. -/
def IsForcedCut (progs : Corpus) (pidx k : Nat) : Prop :=
  let s := progs.getD pidx []
  k = 0 ∨ k = s.length ∨
    (0 < k ∧ k < s.length ∧
      ∀ j, j < progs.length → j ≠ pidx → ¬ OccursIn (slice s (k - 1) (k + 1)) (progs.getD j []))

/-- **Lemma 0 (Forced-Cut Splitting Theorem)**:
    If `b = slice (progs[pidx]) start stop` is delimited by forced cuts at `start` and `stop`,
    and `D` is a valid W2 dictionary for `progs`, then `D` parses `b`. -/
theorem forced_block_parses (progs : Corpus) (cap : Option Nat) (D : List Word)
    (hvalid : ValidDict progs cap D)
    (pidx start stop : Nat) (hpidx : pidx < progs.length)
    (hstart : start ≤ stop) (hstop : stop ≤ (progs.getD pidx []).length)
    (hcutL : IsForcedCut progs pidx start) (hcutR : IsForcedCut progs pidx stop) :
    Parses D (slice (progs.getD pidx []) start stop) := by
  let s := progs.getD pidx []
  have hs_mem : s ∈ progs := by
    have hmem' : progs[pidx]'hpidx ∈ progs := List.getElem_mem hpidx
    have hget : progs.getD pidx [] = progs[pidx]'hpidx := by
      simp [List.getD, List.getElem?_eq_getElem hpidx]
    change progs.getD pidx [] ∈ progs
    rwa [hget]
  obtain ⟨pieces, hmem, hflat⟩ := hvalid.2 s hs_mem
  have no_cross_of_cut : ∀ k, IsForcedCut progs pidx k →
      ∀ (pre : List Word) (x : Word) (post : List Word),
        pieces = pre ++ x :: post →
        ¬ (pre.flatten.length < k ∧ k < pre.flatten.length + x.length) := by
    intro k hcut pre x post hpeq ⟨h1, h2⟩
    rcases hcut with rfl | rfl | ⟨hk0, hklt, hno_other⟩
    · omega
    · have htot : pre.flatten.length + x.length + post.flatten.length = s.length := by
        rw [← hflat, hpeq]; simp [List.flatten_append, List.length_append, Nat.add_assoc]
      dsimp [s] at htot
      omega
    · have hxD : x ∈ D := hmem x (by rw [hpeq]; simp)
      have hxlen : x.length ≥ 2 := by omega
      have hshared : SharedAcrossTwo progs x := ((hvalid.1 x hxD).2.2 hxlen).1
      obtain ⟨i1, i2, hi1, hi2, hne, hoc1, hoc2⟩ := hshared
      have hbg_len : (slice s (k - 1) (k + 1)).length = 2 := by
        rw [slice_length s (k - 1) (k + 1) (by omega) (by dsimp [s]; omega)]; omega
      have hbg_in_x : OccursIn (slice s (k - 1) (k + 1)) x := by
        refine ⟨k - 1 - pre.flatten.length, by rw [hbg_len]; omega, ?_⟩
        have hx_eq : slice s pre.flatten.length (pre.flatten.length + x.length) = x := by
          unfold slice
          rw [← hflat, hpeq, List.flatten_append, List.flatten_cons]
          rw [List.drop_left, Nat.add_sub_cancel_left, List.take_left]
        rw [hbg_len, ← hx_eq]
        unfold slice
        rw [List.drop_take, List.drop_drop, List.take_take]
        have h1' : pre.flatten.length + (k - 1 - pre.flatten.length) = k - 1 := by omega
        have h2' : min 2 (pre.flatten.length + x.length - pre.flatten.length - (k - 1 - pre.flatten.length)) =
                   k + 1 - (k - 1) := by omega
        rw [h1', h2']
      by_cases hi1_eq : i1 = pidx
      · exact hno_other i2 hi2 (fun h => hne (by omega)) (occursIn_trans hbg_in_x hoc2)
      · exact hno_other i1 hi1 hi1_eq (occursIn_trans hbg_in_x hoc1)
  have hstop_le : stop ≤ pieces.flatten.length := by rw [hflat]; exact hstop
  obtain ⟨p_upto, p_after, hp_eq1, hp_upto_flat, _⟩ :=
    flatten_split_at_boundary pieces stop (no_cross_of_cut stop hcutR) hstop_le
  have hstart_le : start ≤ p_upto.flatten.length := by
    rw [hp_upto_flat, List.length_take, hflat]; dsimp [s]; omega
  have hno_start_upto : ∀ (pre : List Word) (x : Word) (post : List Word),
      p_upto = pre ++ x :: post →
      ¬ (pre.flatten.length < start ∧ start < pre.flatten.length + x.length) := by
    intro pre x post hpu
    exact no_cross_of_cut start hcutL pre x (post ++ p_after) (by rw [hp_eq1, hpu]; simp [List.append_assoc])
  obtain ⟨p_before, p_mid, hp_eq2, _, hp_mid_flat⟩ :=
    flatten_split_at_boundary p_upto start hno_start_upto hstart_le
  refine ⟨p_mid, ?_, ?_⟩
  · intro x hx
    apply hmem x
    rw [hp_eq1, hp_eq2]
    exact List.mem_append_left p_after (List.mem_append_right p_before hx)
  · rw [hp_mid_flat, hp_upto_flat, hflat]
    unfold slice
    rw [List.drop_take]

end SixBitLean
