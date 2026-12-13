/-
  SixBitLean.VerifyCore — Formally verified certificate checker and soundness proof
  for Shared Dictionary Capacity under W2 (capped and uncapped).

  Covers:
  - Rank lower-bound certificates (`bits-rank/v1`)
  - Subspace-branching defect trees (`bits-defect-tree/v1`)
  - Generalized in-span DAG-cut trees (`bits-dag-peel/v1`)
  - Recursive Peel trees (`bits-peel-certificate/v1`: `stuck`, `branch`, `peel_branch`, `peel_dual`)

  Master theorem (`verifyCert_sound`):
    `verifyCert progs cap cert = true → ¬ ∃ D, ValidDict progs cap D ∧ D.length ≤ cert.refutes`

  Zero external dependencies. Zero `sorry`.
-/
import SixBitLean.Spec
import SixBitLean.Field
import SixBitLean.LinearAlgebra
import SixBitLean.ForcedBlocks
import SixBitLean.Eligibility

namespace SixBitLean

-- ============================================================================
-- Small helper lemmas for `List.getD`
-- ============================================================================

theorem getD_eq_getElem {α : Type} (L : List α) (i : Nat) (d : α) (h : i < L.length) :
    L.getD i d = L[i]'h := by
  simp [List.getD, List.getElem?_eq_getElem h]

theorem getD_append_left {α : Type} (A B : List α) (i : Nat) (d : α) (h : i < A.length) :
    (A ++ B).getD i d = A.getD i d := by
  rw [getD_eq_getElem (A ++ B) i d (by simp; omega), getD_eq_getElem A i d h,
      List.getElem_append_left h]

theorem getD_append_right {α : Type} (A B : List α) (i : Nat) (d : α) (h : A.length ≤ i) :
    (A ++ B).getD i d = B.getD (i - A.length) d := by
  by_cases hlt : i < (A ++ B).length
  · have hltB : i - A.length < B.length := by simp at hlt; omega
    rw [getD_eq_getElem (A ++ B) i d hlt, getD_eq_getElem B (i - A.length) d hltB,
        List.getElem_append_right h]
  · have hgeB : B.length ≤ i - A.length := by simp at hlt; omega
    simp [List.getD, List.getElem?_eq_none (by omega : (A ++ B).length ≤ i),
          List.getElem?_eq_none hgeB]

theorem getD_mem_of_lt {α : Type} (L : List α) (i : Nat) (d : α) (h : i < L.length) :
    L.getD i d ∈ L := by
  rw [getD_eq_getElem L i d h]
  exact List.getElem_mem h

-- ============================================================================
-- Matrix / Kernel Adjointness and Prefix-Vector Homomorphism
-- ============================================================================

/-- View a `List Nat` as a function `Fin m → Nat` via `getD`. -/
def listVec {m : Nat} (v : List Nat) : Fin m → Nat :=
  fun j => v.getD j.val 0

/-- Projection of a vector `u : Fin m → Nat` through kernel rows `K`. -/
def projK (p : Nat) {m : Nat} (K : List (List Nat)) (u : Fin m → Nat) : Fin K.length → Nat :=
  fun t => dotF p (listVec (K.get t)) u

/-- Pullback `K^T a` of a dual functional `a : Fin K.length → Nat` back to `Fin m → Nat`. -/
def pullbackK (p : Nat) {m : Nat} (K : List (List Nat)) (a : Fin K.length → Nat) : Fin m → Nat :=
  fun j => (List.finRange K.length).foldl (fun acc t => (acc + a t * listVec (K.get t) j) % p) 0

/-- Double-sum exchange over `List α` and `List β` mod `p`. -/
theorem foldl_swap_mod {α β : Type} (p : Nat) (L1 : List α) (L2 : List β) (f : α → β → Nat) :
    L1.foldl (fun acc x => (acc + L2.foldl (fun acc2 y => (acc2 + f x y) % p) 0) % p) 0 % p =
    L2.foldl (fun acc y => (acc + L1.foldl (fun acc2 x => (acc2 + f x y) % p) 0) % p) 0 % p := by
  induction L1 with
  | nil =>
    simp only [List.foldl_nil]
    have hz : L2.foldl (fun acc _ => (acc + 0) % p) 0 = 0 := foldl_zero_mod p L2
    rw [hz]
  | cons a t ih =>
    simp only [List.foldl_cons, Nat.zero_add]
    rw [foldl_add_mod p t _ (L2.foldl (fun acc2 y => (acc2 + f a y) % p) 0 % p)]
    rw [Nat.add_mod (L2.foldl (fun acc2 y => (acc2 + f a y) % p) 0 % p), Nat.mod_mod, ih, ← Nat.add_mod]
    have hstep : ∀ (M : List β),
        M.foldl (fun acc y => (acc + t.foldl (fun acc2 x => (acc2 + f x y) % p) (f a y % p)) % p) 0 % p =
        (M.foldl (fun acc y => (acc + f a y) % p) 0 +
         M.foldl (fun acc y => (acc + t.foldl (fun acc2 x => (acc2 + f x y) % p) 0) % p) 0) % p := by
      intro M
      have h1 : M.foldl (fun acc y => (acc + t.foldl (fun acc2 x => (acc2 + f x y) % p) (f a y % p)) % p) 0 =
                M.foldl (fun acc y => (acc + (f a y + t.foldl (fun acc2 x => (acc2 + f x y) % p) 0)) % p) 0 := by
        apply foldl_mod_eq
        intro y _
        rw [foldl_add_mod p t (fun x => f x y) (f a y % p)]
        simp only [Nat.mod_add_mod]
      rw [h1, foldl_sum_mod]
    rw [hstep L2]

/-- **Adjointness Identity**: `(K^T a) · u ≡ a · (K u) (mod p)`. -/
theorem dotF_pullbackK (p : Nat) {m : Nat} (K : List (List Nat))
    (a : Fin K.length → Nat) (u : Fin m → Nat) :
    dotF p (pullbackK p K a) u % p = dotF p a (projK p K u) % p := by
  unfold dotF pullbackK projK
  have hL : (List.finRange m).foldl
      (fun acc j => (acc + (List.finRange K.length).foldl (fun acc2 t => (acc2 + a t * listVec (K.get t) j) % p) 0 * u j) % p) 0 =
      (List.finRange m).foldl
      (fun acc j => (acc + (List.finRange K.length).foldl (fun acc2 t => (acc2 + a t * (listVec (K.get t) j * u j)) % p) 0) % p) 0 := by
    apply foldl_mod_eq
    intro j _
    rw [Nat.mul_comm _ (u j), ← foldl_scale_mod]
    have hmul : (List.finRange K.length).foldl (fun acc2 t => (acc2 + u j * (a t * listVec (K.get t) j)) % p) 0 =
                (List.finRange K.length).foldl (fun acc2 t => (acc2 + a t * (listVec (K.get t) j * u j)) % p) 0 := by
      apply foldl_mod_eq
      intro t _
      have : u j * (a t * listVec (K.get t) j) = a t * (listVec (K.get t) j * u j) := by
        rw [Nat.mul_comm (u j), Nat.mul_assoc]
      rw [this]
    rw [hmul]
  have hR : (List.finRange K.length).foldl
      (fun acc t => (acc + a t * (List.finRange m).foldl (fun acc2 j => (acc2 + listVec (K.get t) j * u j) % p) 0) % p) 0 =
      (List.finRange K.length).foldl
      (fun acc t => (acc + (List.finRange m).foldl (fun acc2 j => (acc2 + a t * (listVec (K.get t) j * u j)) % p) 0) % p) 0 := by
    apply foldl_mod_eq
    intro t _
    rw [← foldl_scale_mod]
  rw [hL]
  change (List.finRange m).foldl _ 0 % p =
         (List.finRange K.length).foldl (fun acc t => (acc + a t * (List.finRange m).foldl (fun acc2 j => (acc2 + listVec (K.get t) j * u j) % p) 0) % p) 0 % p
  rw [hR]
  exact foldl_swap_mod p (List.finRange m) (List.finRange K.length) (fun j t => a t * (listVec (K.get t) j * u j))

/-- Pullback of any dual annihilates any vector in the kernel of `K`. -/
theorem dotF_pullbackK_zero (p : Nat) {m : Nat} (K : List (List Nat))
    (a : Fin K.length → Nat) (u : Fin m → Nat)
    (hker : ∀ t : Fin K.length, dotF p (listVec (K.get t)) u % p = 0) :
    dotF p (pullbackK p K a) u % p = 0 := by
  rw [dotF_pullbackK]
  unfold dotF projK
  have hz : (List.finRange K.length).foldl (fun acc t => (acc + a t * dotF p (listVec (K.get t)) u) % p) 0 =
            (List.finRange K.length).foldl (fun acc _ => (acc + 0) % p) 0 := by
    apply foldl_mod_eq
    intro t _
    rw [Nat.mul_mod, hker t, Nat.mul_zero, Nat.zero_mod]
  rw [hz, foldl_zero_mod, Nat.zero_mod]

/-- Powers of a nonzero base mod prime `p` remain nonzero mod `p`. -/
theorem pow_mod_ne_zero {p b : Nat} (hp : IsPrime p) (hb : b % p ≠ 0) (k : Nat) :
    (b ^ k) % p ≠ 0 := by
  induction k with
  | zero =>
    have hp2 := hp.1
    simp only [Nat.pow_zero]
    rw [Nat.mod_eq_of_lt (by omega)]
    omega
  | succ n ih =>
    rw [Nat.pow_succ]
    intro h0
    rcases prime_dvd_mul hp h0 with h1 | h2
    · exact ih h1
    · exact hb h2

/-- Linearity of `projK` over `wordVec` concatenation. -/
theorem projK_wordVec_append (p b : Nat) (alpha : List Nat) (K : List (List Nat))
    (x y : Word) (t : Fin K.length) :
    projK p K (wordVec p b alpha (x ++ y)) t % p =
    (projK p K (wordVec p b alpha x) t + b ^ x.length * projK p K (wordVec p b alpha y) t) % p := by
  unfold projK dotF
  have h1 : (List.finRange alpha.length).foldl
      (fun acc j => (acc + listVec (K.get t) j * wordVec p b alpha (x ++ y) j) % p) 0 =
      (List.finRange alpha.length).foldl
      (fun acc j => (acc + (listVec (K.get t) j * wordVec p b alpha x j +
                            b ^ x.length * (listVec (K.get t) j * wordVec p b alpha y j))) % p) 0 := by
    apply foldl_mod_eq
    intro j _
    rw [Nat.mul_mod (listVec (K.get t) j), wordVec_append p b alpha x y j]
    simp only [Nat.mul_mod_mod]
    rw [Nat.mod_mul_mod, Nat.mul_add]
    have hassoc : listVec (K.get t) j * (b ^ x.length * wordVec p b alpha y j) =
                  b ^ x.length * (listVec (K.get t) j * wordVec p b alpha y j) := by
      rw [← Nat.mul_assoc, Nat.mul_comm (listVec (K.get t) j), Nat.mul_assoc]
    rw [hassoc]
  rw [h1, foldl_sum_mod, Nat.add_mod, foldl_scale_mod]
  simp only [Nat.mod_add_mod, Nat.add_mod_mod]

/-- Materialized `wordVec` as a `List Nat` of length `alpha.length`. -/
def computeWordVec (p b : Nat) (alpha : List Nat) (w : Word) : List Nat :=
  (List.finRange alpha.length).map (wordVec p b alpha w)

theorem listVec_computeWordVec (p b : Nat) (alpha : List Nat) (w : Word) (j : Fin alpha.length) :
    listVec (computeWordVec p b alpha w) j = wordVec p b alpha w j := by
  unfold listVec computeWordVec
  have hlen : (List.map (wordVec p b alpha w) (List.finRange alpha.length)).length = alpha.length := by
    simp
  rw [getD_eq_getElem _ _ _ (by rw [hlen]; exact j.isLt)]
  simp

/-- Fast `dot` on two `List Nat` of equal length `m`. -/
def dotList (p : Nat) (a b : List Nat) : Nat :=
  go a b 0
where
  go : List Nat → List Nat → Nat → Nat
    | x :: xs, y :: ys, acc => go xs ys ((acc + x * y) % p)
    | _, _, acc => acc

theorem dotList_go_add (p : Nat) (a b : List Nat) (init : Nat) :
    dotList.go p a b init % p = (init + dotList.go p a b 0) % p := by
  induction a generalizing b init with
  | nil => simp [dotList.go]
  | cons x xs ih =>
    cases b with
    | nil => simp [dotList.go]
    | cons y ys =>
      simp only [dotList.go, Nat.zero_add]
      rw [ih ys ((init + x * y) % p)]
      rw [Nat.add_mod init (dotList.go p xs ys (x * y % p))]
      rw [ih ys (x * y % p)]
      simp only [Nat.mod_add_mod, Nat.add_mod_mod, Nat.add_assoc]

theorem dotList_eq_dotF (p m : Nat) (a b : List Nat) (ha : a.length = m) (hb : b.length = m) :
    dotList p a b % p = dotF p (listVec (m := m) a) (listVec (m := m) b) % p := by
  unfold dotList dotF listVec
  induction m generalizing a b with
  | zero =>
    cases a <;> cases b <;> simp_all [dotList.go]
  | succ n ih =>
    cases a with
    | nil => simp at ha
    | cons x xs =>
      cases b with
      | nil => simp at hb
      | cons y ys =>
        simp only [List.length_cons, Nat.succ.injEq] at ha hb
        simp only [dotList.go, Nat.zero_add, List.finRange_succ, List.foldl_cons, List.foldl_map]
        rw [dotList_go_add p xs ys (x * y % p)]
        simp only [Fin.val_zero, Fin.val_succ, List.getD_cons_zero, List.getD_cons_succ]
        rw [foldl_add_mod p (List.finRange n) (fun j => xs.getD j.val 0 * ys.getD j.val 0) (x * y % p)]
        rw [Nat.add_mod (x * y % p), ih xs ys ha hb]
        simp only [Nat.mod_add_mod, Nat.add_mod_mod]

/-- Compute `phi(w)` as a `List Nat` of length `K.length`. -/
def computePhi (p b : Nat) (alpha : List Nat) (K : List (List Nat)) (w : Word) : List Nat :=
  let v := computeWordVec p b alpha w
  K.map (fun row => dotList p row v)

/-- Check `dotF p (listVec a) (listVec b) % p = 0` via fast `dotList`. -/
def checkOrth (p m : Nat) (a b : List Nat) : Bool :=
  decide (a.length == m) && decide (b.length == m) && decide (dotList p a b % p == 0)

theorem checkOrth_sound (p m : Nat) (a b : List Nat) (h : checkOrth p m a b = true) :
    a.length = m ∧ b.length = m ∧ dotF p (listVec (m := m) a) (listVec (m := m) b) % p = 0 := by
  unfold checkOrth at h
  simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at h
  obtain ⟨⟨ha, hb⟩, hdot⟩ := h
  refine ⟨ha, hb, ?_⟩
  rw [← dotList_eq_dotF p m a b ha hb]
  exact hdot

/-- Check `dotF p (listVec a) (listVec b) % p ≠ 0` via fast `dotList`. -/
def checkNonOrth (p m : Nat) (a b : List Nat) : Bool :=
  decide (a.length == m) && decide (b.length == m) && decide (dotList p a b % p != 0)

theorem checkNonOrth_sound (p m : Nat) (a b : List Nat) (h : checkNonOrth p m a b = true) :
    a.length = m ∧ b.length = m ∧ dotF p (listVec (m := m) a) (listVec (m := m) b) % p ≠ 0 := by
  unfold checkNonOrth at h
  simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq, bne_iff_ne] at h
  obtain ⟨⟨ha, hb⟩, hdot⟩ := h
  refine ⟨ha, hb, ?_⟩
  rw [← dotList_eq_dotF p m a b ha hb]
  exact hdot

/-- Check lower-triangularity of `(vecs, duals)` (both length `r`, each vector length `m`). -/
def checkTriangular (p m : Nat) (vecs duals : List (List Nat)) : Bool :=
  decide (vecs.length == duals.length) &&
  (List.finRange vecs.length).all fun i =>
    let vi := vecs.getD i.val []
    let hi := duals.getD i.val []
    checkNonOrth p m hi vi &&
    (List.finRange i.val).all fun j =>
      checkOrth p m hi (vecs.getD j.val [])

theorem checkTriangular_sound (p m : Nat) (vecs duals : List (List Nat))
    (h : checkTriangular p m vecs duals = true) :
    vecs.length = duals.length ∧
    (∀ i : Fin vecs.length,
      dotF p (listVec (m := m) (duals.getD i.val [])) (listVec (m := m) (vecs.getD i.val [])) % p ≠ 0) ∧
    (∀ (i j : Fin vecs.length), j.val < i.val →
      dotF p (listVec (m := m) (duals.getD i.val [])) (listVec (m := m) (vecs.getD j.val [])) % p = 0) := by
  unfold checkTriangular at h
  simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq, List.all_eq_true] at h
  obtain ⟨hlen, hall⟩ := h
  refine ⟨hlen, ?_, ?_⟩
  · intro i
    have hi := hall i (List.mem_finRange i)
    exact (checkNonOrth_sound p m _ _ hi.1).2.2
  · intro i j hlt
    have hi := hall i (List.mem_finRange i)
    have hj := hi.2 ⟨j.val, hlt⟩ (List.mem_finRange _)
    exact (checkOrth_sound p m _ _ hj).2.2

/-- Compute `lam * diff + Σ_t coords[t] * basis[t] mod p` in dimension `d`,
    and verify it equals `target` mod `p`. -/
def checkSpanStep (p d : Nat) (basis : List (List Nat)) (target diff : List Nat)
    (lam : Nat) (coords : List Nat) : Bool :=
  decide (lam % p != 0) &&
  decide (coords.length == basis.length) &&
  decide (target.length == d) &&
  decide (diff.length == d) &&
  (List.finRange d).all fun c =>
    let lhs := (List.zipWith (fun co brow => (co * brow.getD c.val 0) % p) coords basis).foldl
      (fun acc v => (acc + v) % p) ((lam * diff.getD c.val 0) % p)
    lhs % p == target.getD c.val 0 % p

/-- Helper: express `lam * eVec + Σ_t coords[t] * u_t` as a vector in `Fin m → Nat`. -/
def buildCombVec (p : Nat) {m s : Nat} (lam : Nat) (eVec : Fin m → Nat)
    (coords : List Nat) (u : Fin s → Fin m → Nat) : Fin m → Nat :=
  fun j => (List.finRange s).foldl
    (fun acc t => (acc + coords.getD t.val 0 * u t j) % p) ((lam * eVec j) % p)

theorem buildCombVec_inSpan {p m s : Nat} {S : List (Fin m → Nat)}
    (lam : Nat) (eVec : Fin m → Nat) (he : InSpanF p S eVec)
    (coords : List Nat) (u : Fin s → Fin m → Nat) (hu : ∀ t, InSpanF p S (u t)) :
    InSpanF p S (buildCombVec p lam eVec coords u) := by
  unfold buildCombVec
  suffices ∀ (L : List (Fin s)),
      InSpanF p S (fun j => L.foldl (fun acc t => (acc + coords.getD t.val 0 * u t j) % p) ((lam * eVec j) % p)) from
    this (List.finRange s)
  intro L
  induction L with
  | nil => exact InSpanF_smul lam he
  | cons a rest ih =>
    have hbase := InSpanF_smul (coords.getD a.val 0) (hu a)
    have hsum := InSpanF_add hbase ih
    refine InSpanF.cong _ _ ?_ hsum
    intro j
    simp only [List.foldl_cons]
    rw [foldl_add_mod p rest (fun t => coords.getD t.val 0 * u t j) (((lam * eVec j) % p + coords.getD a.val 0 * u a j) % p)]
    rw [Nat.add_mod ((coords.getD a.val 0 * u a j) % p)]
    rw [foldl_add_mod p rest (fun t => coords.getD t.val 0 * u t j) ((lam * eVec j) % p)]
    simp only [Nat.mod_add_mod, Nat.add_mod_mod]
    have hre : lam * eVec j + coords.getD a.val 0 * u a j +
               List.foldl (fun acc j_1 => (acc + coords.getD j_1.val 0 * u j_1 j) % p) 0 rest =
               coords.getD a.val 0 * u a j +
               (lam * eVec j + List.foldl (fun acc j_1 => (acc + coords.getD j_1.val 0 * u j_1 j) % p) 0 rest) := by omega
    rw [hre, Nat.mod_mod]

/-- Helper: `dotF` of `buildCombVec` equals the same linear combination of `dotF`s mod `p`. -/
theorem dotF_buildCombVec {p m s : Nat} (row : Fin m → Nat)
    (lam : Nat) (eVec : Fin m → Nat) (coords : List Nat) (u : Fin s → Fin m → Nat) :
    dotF p row (buildCombVec p lam eVec coords u) % p =
    ((List.finRange s).foldl
      (fun acc t => (acc + coords.getD t.val 0 * dotF p row (u t)) % p)
      ((lam * dotF p row eVec) % p)) % p := by
  unfold dotF buildCombVec
  have hL : (List.finRange m).foldl
      (fun acc j => (acc + row j * (List.finRange s).foldl
        (fun acc2 t => (acc2 + coords.getD t.val 0 * u t j) % p) ((lam * eVec j) % p)) % p) 0 =
      (List.finRange m).foldl
      (fun acc j => (acc + (lam * (row j * eVec j) +
        (List.finRange s).foldl (fun acc2 t => (acc2 + coords.getD t.val 0 * (row j * u t j)) % p) 0)) % p) 0 := by
    apply foldl_mod_eq
    intro j _
    rw [Nat.mul_mod (row j), foldl_add_mod p (List.finRange s) _ ((lam * eVec j) % p)]
    simp only [Nat.mul_mod_mod, Nat.mod_add_mod]
    rw [Nat.mod_mul_mod, Nat.mul_add, Nat.add_mod]
    rw [← foldl_scale_mod]
    have h1 : (List.finRange s).foldl (fun acc2 t => (acc2 + row j * (coords.getD t.val 0 * u t j)) % p) 0 =
              (List.finRange s).foldl (fun acc2 t => (acc2 + coords.getD t.val 0 * (row j * u t j)) % p) 0 := by
      apply foldl_mod_eq; intro t _
      have : row j * (coords.getD t.val 0 * u t j) = coords.getD t.val 0 * (row j * u t j) := by
        rw [← Nat.mul_assoc, Nat.mul_comm (row j), Nat.mul_assoc]
      rw [this]
    rw [h1]
    have h2 : row j * (lam * eVec j) = lam * (row j * eVec j) := by
      rw [← Nat.mul_assoc, Nat.mul_comm (row j), Nat.mul_assoc]
    rw [h2]
    simp only [Nat.mod_add_mod, Nat.add_mod_mod]
  rw [hL, foldl_sum_mod, Nat.add_mod, foldl_scale_mod]
  rw [foldl_swap_mod p (List.finRange m) (List.finRange s) (fun j t => coords.getD t.val 0 * (row j * u t j))]
  have hR : (List.finRange s).foldl
      (fun acc t => (acc + (List.finRange m).foldl (fun acc2 j => (acc2 + coords.getD t.val 0 * (row j * u t j)) % p) 0) % p) 0 =
      (List.finRange s).foldl
      (fun acc t => (acc + coords.getD t.val 0 * (List.finRange m).foldl (fun acc2 j => (acc2 + row j * u t j) % p) 0) % p) 0 := by
    apply foldl_mod_eq
    intro t _
    rw [foldl_scale_mod]
  rw [hR, foldl_add_mod p (List.finRange s) _ ((lam * _) % p)]
  simp only [Nat.mod_add_mod, Nat.add_mod_mod]

/-- Check `zipWith` foldl matches `finRange` foldl when lengths match. -/
theorem zipWith_foldl_eq_finRange (p : Nat) (coords : List Nat) (basis : List (List Nat))
    (c : Nat) (init : Nat) (hlen : coords.length = basis.length) :
    (List.zipWith (fun co brow => (co * brow.getD c 0) % p) coords basis).foldl
      (fun acc v => (acc + v) % p) init % p =
    (List.finRange basis.length).foldl
      (fun acc t => (acc + coords.getD t.val 0 * (basis.getD t.val []).getD c 0) % p) init % p := by
  induction basis generalizing coords init with
  | nil =>
    cases coords <;> simp_all
  | cons b bs ih =>
    cases coords with
    | nil => simp at hlen
    | cons co cos =>
      simp only [List.length_cons, Nat.succ.injEq] at hlen
      simp only [List.zipWith_cons_cons, List.foldl_cons, List.length_cons]
      rw [List.finRange_succ, List.foldl_cons, List.foldl_map]
      simp only [Fin.val_zero, Fin.val_succ, List.getD_cons_zero, List.getD_cons_succ]
      have hinit : (init + (co * b.getD c 0) % p) % p = (init + co * b.getD c 0) % p := by
        simp only [Nat.add_mod_mod]
      rw [hinit]
      exact ih cos ((init + co * b.getD c 0) % p) hlen

-- ============================================================================
-- Certificate Data Structures (Rank, Defect Tree, DAG-Cut, and Peel)
-- ============================================================================

/-- Mapping of one crossing interval `(i, j)` to a child branch + linear combination witness. -/
structure CoverMap where
  i : Nat
  j : Nat
  childIdx : Nat
  lam : Nat
  coords : List Nat
  deriving Repr

/-- A Peel packing occurrence `(loc, pos)` with its certified `maxShared` array. -/
structure PackingOcc where
  loc : BlockLoc
  pos : Nat
  maxShared : List Nat
  deriving Repr

/-- Secondary Peel proof tree (at an outer `spare = 0` node). -/
inductive PeelNode where
  | dualLeaf (packing : List PackingOcc) : PeelNode
  | fracDualLeaf (denom : Nat) (weighted : List (PackingOcc × Nat)) : PeelNode
  | peelBranch (loc : BlockLoc) (pos : Nat) (maxShared : List Nat)
      (inChildren : List (List Nat × List Nat × PeelNode))
      (coverMaps : List CoverMap)
      (outChild : Option PeelNode) : PeelNode

/-- Primary proof tree node (covers rank, defect-tree, DAG-cut, and Peel). -/
inductive ProofNode where
  | rankLeaf : ProofNode
  | stuckLeaf (loc : BlockLoc) (reach : List Bool) (maxShared : List Nat) (annih : List Nat) : ProofNode
  | branchNode (loc : BlockLoc) (reach : List Bool) (maxShared : List Nat)
      (children : List (List Nat × List Nat × ProofNode))
      (coverMaps : List CoverMap) : ProofNode
  | peelNode (sOut : List Nat) (sOutAnnihs : List (List Nat)) (fPerpAnnihs : List (List Nat))
      (alphaIn : List Nat) (rankBlocksIn : List BlockLoc) (rankDualsIn : List (List Nat))
      (kernelIn : List (List Nat)) (peelRoot : PeelNode) : ProofNode

/-- Complete self-contained witness certificate checked by `verifyCert`. -/
structure WitnessCert where
  p : Nat
  b : Nat
  alpha : List Nat
  refutes : Nat
  rankBlocks : List BlockLoc
  rankDuals : List (List Nat)
  kernel : List (List Nat)
  root : ProofNode

-- ============================================================================
-- Fast Prefix-Phi Table
-- ============================================================================

/-- Fast O(|blk|) incremental prefix-phi computation. -/
def addScaledVec (p scale : Nat) (acc delta : List Nat) : List Nat :=
  List.zipWith (fun a d => (a + scale * d) % p) acc delta

def computePrefixPhiGo (p b : Nat) (alpha : List Nat) (K : List (List Nat))
    (pow : Nat) (cur : List Nat) : Word → List (List Nat)
  | [] => [cur]
  | c :: rest =>
    let nxt := addScaledVec p pow cur (computePhi p b alpha K [c])
    cur :: computePrefixPhiGo p b alpha K ((pow * b) % p) nxt rest

/-- Compute prefix `phi` vectors `P[k] = phi(b.take k)` for `k = 0 .. b.length` in O(|blk|). -/
def computePrefixPhi (p b : Nat) (alpha : List Nat) (K : List (List Nat)) (blk : Word) : List (List Nat) :=
  computePrefixPhiGo p b alpha K (1 % p) (List.replicate K.length 0) blk

theorem listVec_computePhi (p b : Nat) (alpha : List Nat) (K : List (List Nat)) (w : Word)
    (hK : ∀ row ∈ K, row.length = alpha.length) (t : Fin K.length) :
    listVec (m := K.length) (computePhi p b alpha K w) t % p =
    projK p K (wordVec p b alpha w) t % p := by
  unfold listVec computePhi projK
  have hlen : (K.map (fun row => dotList p row (computeWordVec p b alpha w))).length = K.length := by simp
  rw [getD_eq_getElem _ _ _ (by rw [hlen]; exact t.isLt)]
  simp only [List.getElem_map]
  have hrow : K[t.val].length = alpha.length := hK K[t.val] (List.getElem_mem t.isLt)
  have hv : (computeWordVec p b alpha w).length = alpha.length := by simp [computeWordVec]
  rw [dotList_eq_dotF p alpha.length K[t.val] (computeWordVec p b alpha w) hrow hv]
  have hcong := dotF_cong (p := p) (listVec (m := alpha.length) K[t.val])
    (listVec (m := alpha.length) (computeWordVec p b alpha w))
    (wordVec p b alpha w)
    (fun j => by rw [listVec_computeWordVec])
  rw [hcong]
  rfl

theorem computePrefixPhiGo_entry_length (p b : Nat) (alpha : List Nat) (K : List (List Nat))
    (blk : Word) (pow : Nat) (cur : List Nat) (hcur : cur.length = K.length)
    (k : Nat) (hk : k ≤ blk.length) :
    ((computePrefixPhiGo p b alpha K pow cur blk).getD k []).length = K.length := by
  induction blk generalizing pow cur k with
  | nil =>
    have hk0 : k = 0 := by simp at hk; omega
    subst hk0; simp [computePrefixPhiGo, hcur]
  | cons c rest ih =>
    cases k with
    | zero => simp [computePrefixPhiGo, hcur]
    | succ k' =>
      simp only [computePrefixPhiGo, List.getD_cons_succ]
      have hnxt : (addScaledVec p pow cur (computePhi p b alpha K [c])).length = K.length := by
        simp [addScaledVec, computePhi, hcur]
      exact ih ((pow * b) % p) _ hnxt k' (by simp at hk; omega)

theorem computePrefixPhi_entry_length (p b : Nat) (alpha : List Nat) (K : List (List Nat))
    (blk : Word) (k : Nat) (hk : k ≤ blk.length) :
    ((computePrefixPhi p b alpha K blk).getD k []).length = K.length :=
  computePrefixPhiGo_entry_length p b alpha K blk (1 % p) (List.replicate K.length 0) (by simp) k hk

theorem projK_nil (p b : Nat) (alpha : List Nat) (K : List (List Nat)) (t : Fin K.length) :
    projK p K (wordVec p b alpha []) t % p = 0 := by
  unfold projK dotF
  have hz : (List.finRange alpha.length).foldl
      (fun acc j => (acc + listVec (m := alpha.length) (K.get t) j * wordVec p b alpha [] j) % p) 0 =
      (List.finRange alpha.length).foldl (fun acc _ => (acc + 0) % p) 0 := by
    apply foldl_mod_eq
    intro j _
    simp [wordVec]
  rw [hz, foldl_zero_mod, Nat.zero_mod]

theorem computePrefixPhiGo_spec (p b : Nat) (alpha : List Nat) (K : List (List Nat))
    (hK : ∀ row ∈ K, row.length = alpha.length)
    (blk : Word) (pow : Nat) (cur : List Nat) (hcur : cur.length = K.length)
    (k : Nat) (hk : k ≤ blk.length) (t : Fin K.length) :
    ((computePrefixPhiGo p b alpha K pow cur blk).getD k []).getD t.val 0 % p =
    (cur.getD t.val 0 + pow * projK p K (wordVec p b alpha (blk.take k)) t) % p := by
  induction blk generalizing pow cur k with
  | nil =>
    have hk0 : k = 0 := by simp at hk; omega
    subst hk0
    simp only [computePrefixPhiGo, List.getD_cons_zero, List.take_nil]
    rw [Nat.add_mod, Nat.mul_mod pow, projK_nil, Nat.mul_zero, Nat.zero_mod, Nat.add_zero, Nat.mod_mod]
  | cons c rest ih =>
    cases k with
    | zero =>
      simp only [computePrefixPhiGo, List.getD_cons_zero, List.take_zero]
      rw [Nat.add_mod, Nat.mul_mod pow, projK_nil, Nat.mul_zero, Nat.zero_mod, Nat.add_zero, Nat.mod_mod]
    | succ k' =>
      simp only [computePrefixPhiGo, List.getD_cons_succ]
      let phiC := computePhi p b alpha K [c]
      let nxt := addScaledVec p pow cur phiC
      have hphiLen : phiC.length = K.length := by simp [phiC, computePhi]
      have hnxtLen : nxt.length = K.length := by simp [nxt, addScaledVec, hcur, hphiLen]
      rw [ih ((pow * b) % p) nxt hnxtLen k' (by simp at hk; omega)]
      have hnxt_t : nxt.getD t.val 0 = (cur.getD t.val 0 + pow * phiC.getD t.val 0) % p := by
        dsimp [nxt, addScaledVec]
        rw [getD_eq_getElem _ _ _ (by rw [List.length_zipWith, hcur, hphiLen, Nat.min_self]; exact t.isLt)]
        simp only [List.getElem_zipWith]
        rw [getD_eq_getElem cur t.val 0 (by omega), getD_eq_getElem phiC t.val 0 (by omega)]
      have hphi_t : phiC.getD t.val 0 % p = projK p K (wordVec p b alpha [c]) t % p :=
        listVec_computePhi p b alpha K [c] hK t
      have htake : (c :: rest).take (k' + 1) = [c] ++ rest.take k' := by simp
      have happ := projK_wordVec_append p b alpha K [c] (rest.take k') t
      simp only [List.length_singleton, Nat.pow_one] at happ
      rw [htake, hnxt_t]
      rw [Nat.add_mod ((cur.getD t.val 0 + pow * phiC.getD t.val 0) % p)]
      rw [Nat.mod_mod, Nat.mul_mod (pow * b % p), Nat.mod_mod, ← Nat.mul_mod]
      rw [Nat.add_mod (cur.getD t.val 0) (pow * projK p K (wordVec p b alpha ([c] ++ rest.take k')) t)]
      rw [Nat.mul_mod pow (projK p K (wordVec p b alpha ([c] ++ rest.take k')) t), happ, ← Nat.mul_mod, Nat.mul_add]
      rw [Nat.add_mod (cur.getD t.val 0) (pow * phiC.getD t.val 0)]
      rw [Nat.mul_mod pow (phiC.getD t.val 0), hphi_t, ← Nat.mul_mod]
      have hassoc : pow * b * projK p K (wordVec p b alpha (rest.take k')) t =
                    pow * (b * projK p K (wordVec p b alpha (rest.take k')) t) := Nat.mul_assoc _ _ _
      rw [hassoc]
      simp only [Nat.mod_add_mod, Nat.add_mod_mod, Nat.add_assoc]

theorem computePrefixPhi_spec (p b : Nat) (alpha : List Nat) (K : List (List Nat))
    (hK : ∀ row ∈ K, row.length = alpha.length)
    (blk : Word) (k : Nat) (hk : k ≤ blk.length) (t : Fin K.length) :
    ((computePrefixPhi p b alpha K blk).getD k []).getD t.val 0 % p =
    projK p K (wordVec p b alpha (blk.take k)) t % p := by
  unfold computePrefixPhi
  rw [computePrefixPhiGo_spec p b alpha K hK blk (1 % p) (List.replicate K.length 0) (by simp) k hk t]
  have hrep : (List.replicate K.length 0).getD t.val 0 = 0 := by
    rw [getD_eq_getElem _ _ _ (by simp)]
    exact List.getElem_replicate ..
  simp only [hrep, Nat.zero_add, Nat.mod_mul_mod, Nat.one_mul]

/-- Difference `(P[j] - P[i]) mod p` of two `List Nat` of length `d`. -/
def vecSubMod (p : Nat) (vj vi : List Nat) : List Nat :=
  List.zipWith (fun x y => (x % p + p - y % p) % p) vj vi

theorem vecSubMod_eq_scaled_phi (p b : Nat) (hp : IsPrime p) (alpha : List Nat) (K : List (List Nat))
    (hK : ∀ row ∈ K, row.length = alpha.length)
    (blk : Word) (i j : Nat) (hij : i ≤ j) (hj : j ≤ blk.length) (t : Fin K.length) :
    let P := computePrefixPhi p b alpha K blk
    listVec (m := K.length) (vecSubMod p (P.getD j []) (P.getD i [])) t % p =
    (b ^ i * projK p K (wordVec p b alpha (slice blk i j)) t) % p := by
  intro P
  have hp2 := hp.1
  have hsplit : blk.take i ++ slice blk i j = blk.take j := by
    unfold slice
    have htake : (blk.drop i).take (j - i) = (blk.take j).drop i := by
      rw [List.drop_take]
    rw [htake]
    have hti : blk.take i = (blk.take j).take i := by
      rw [List.take_take, Nat.min_eq_left hij]
    rw [hti, List.take_append_drop]
  unfold listVec vecSubMod
  have hli : (P.getD i []).length = K.length := computePrefixPhi_entry_length p b alpha K blk i (by omega)
  have hlj : (P.getD j []).length = K.length := computePrefixPhi_entry_length p b alpha K blk j hj
  have hlz : (List.zipWith (fun x y => (x % p + p - y % p) % p) (P.getD j []) (P.getD i [])).length = K.length := by
    rw [List.length_zipWith, hlj, hli, Nat.min_self]
  rw [getD_eq_getElem _ _ _ (by rw [hlz]; exact t.isLt)]
  simp only [List.getElem_zipWith]
  have hci : (P.getD i [])[t.val] % p = projK p K (wordVec p b alpha (blk.take i)) t % p := by
    have := computePrefixPhi_spec p b alpha K hK blk i (by omega) t
    rwa [getD_eq_getElem (P.getD i []) t.val 0 (by omega)] at this
  have hcj : (P.getD j [])[t.val] % p = projK p K (wordVec p b alpha (blk.take j)) t % p := by
    have := computePrefixPhi_spec p b alpha K hK blk j hj t
    rwa [getD_eq_getElem (P.getD j []) t.val 0 (by omega)] at this
  rw [Nat.mod_mod, hcj, hci]
  have happ := projK_wordVec_append p b alpha K (blk.take i) (slice blk i j) t
  rw [hsplit] at happ
  have hlen_ti : (blk.take i).length = i := by rw [List.length_take]; omega
  rw [hlen_ti] at happ
  rw [happ]
  let A := projK p K (wordVec p b alpha (blk.take i)) t
  let B := b ^ i * projK p K (wordVec p b alpha (slice blk i j)) t
  have hAlt : A % p < p := Nat.mod_lt A (by omega)
  have hBlt : B % p < p := Nat.mod_lt B (by omega)
  change ((A + B) % p + p - A % p) % p = B % p
  rw [Nat.add_mod A B p]
  by_cases hsum : A % p + B % p < p
  · rw [Nat.mod_eq_of_lt hsum]
    have : A % p + B % p + p - A % p = B % p + p := by omega
    rw [this, Nat.add_mod_right, Nat.mod_eq_of_lt hBlt]
  · have hlt2 : A % p + B % p - p < p := by omega
    have hmod2 : (A % p + B % p) % p = A % p + B % p - p := by
      calc (A % p + B % p) % p
          = ((A % p + B % p - p) + p) % p := by congr 1; omega
        _ = (A % p + B % p - p) % p := Nat.add_mod_right _ _
        _ = A % p + B % p - p := Nat.mod_eq_of_lt hlt2
    rw [hmod2]
    have h2 : A % p + B % p - p + p - A % p = B % p := by omega
    rw [h2, Nat.mod_eq_of_lt hBlt]

-- ============================================================================
-- Soundness Engine: Node Invariant and Verifiers
-- ============================================================================

/-- Invariant at an outer proof node. -/
def NodeInv (p b : Nat) (alpha : List Nat) (K : List (List Nat)) (D : List Word)
    (basis annih : List (List Nat)) : Prop :=
  basis.length = annih.length ∧
  (∀ t : Fin basis.length, (basis.getD t.val []).length = K.length) ∧
  (∀ t : Fin basis.length,
    dotF p (listVec (m := K.length) (annih.getD t.val [])) (listVec (m := K.length) (basis.getD t.val [])) % p ≠ 0) ∧
  (∀ (t u : Fin basis.length), u.val < t.val →
    dotF p (listVec (m := K.length) (annih.getD t.val [])) (listVec (m := K.length) (basis.getD u.val [])) % p = 0) ∧
  ∃ uVecs : Fin basis.length → Fin alpha.length → Nat,
    (∀ t, InSpanF p (D.map (wordVec p b alpha)) (uVecs t)) ∧
    (∀ (t : Fin basis.length) (c : Fin K.length),
      projK p K (uVecs t) c % p = (basis.getD t.val []).getD c.val 0 % p)

/-- **Combined Dimension Contradiction**:
    From `r` triangular rank blocks + `s` outer `NodeInv` vectors, `r + s ≤ D.length`. -/
theorem combined_dim_bound (p b : Nat) (hp : IsPrime p) (alpha : List Nat)
    (K : List (List Nat)) (D : List Word)
    (rankVecs rankDuals : List (List Nat))
    (hrankLen : rankVecs.length = rankDuals.length)
    (hrankSpan : ∀ i : Fin rankVecs.length, InSpanF p (D.map (wordVec p b alpha)) (listVec (m := alpha.length) (rankVecs.getD i.val [])))
    (hrankDiag : ∀ i : Fin rankVecs.length,
      dotF p (listVec (m := alpha.length) (rankDuals.getD i.val [])) (listVec (m := alpha.length) (rankVecs.getD i.val [])) % p ≠ 0)
    (hrankLow : ∀ (i j : Fin rankVecs.length), j.val < i.val →
      dotF p (listVec (m := alpha.length) (rankDuals.getD i.val [])) (listVec (m := alpha.length) (rankVecs.getD j.val [])) % p = 0)
    (hKorth : ∀ (t : Fin K.length) (i : Fin rankVecs.length),
      dotF p (listVec (m := alpha.length) (K.get t)) (listVec (m := alpha.length) (rankVecs.getD i.val [])) % p = 0)
    (basis annih : List (List Nat))
    (hinv : NodeInv p b alpha K D basis annih) :
    rankVecs.length + basis.length ≤ D.length := by
  obtain ⟨_, _, hBdiag, hBlow, uVecs, huSpan, huProj⟩ := hinv
  let r := rankVecs.length
  let s := basis.length
  let w : Fin (r + s) → Fin alpha.length → Nat := fun idx =>
    if h : idx.val < r then listVec (rankVecs.getD idx.val [])
    else uVecs ⟨idx.val - r, by omega⟩
  let h : Fin (r + s) → Fin alpha.length → Nat := fun idx =>
    if hlt : idx.val < r then listVec (rankDuals.getD idx.val [])
    else pullbackK p K (listVec (annih.getD (idx.val - r) []))
  have hdiag : ∀ i : Fin (r + s), dotF p (h i) (w i) % p ≠ 0 := by
    intro i
    dsimp only [h, w]
    split
    · next hlt => exact hrankDiag ⟨i.val, hlt⟩
    · next hge =>
      rw [dotF_pullbackK]
      let ti : Fin s := ⟨i.val - r, by omega⟩
      have hcong := dotF_cong (p := p) (listVec (m := K.length) (annih.getD ti.val []))
        (projK p K (uVecs ti)) (listVec (m := K.length) (basis.getD ti.val []))
        (fun c => huProj ti c)
      rw [hcong]
      exact hBdiag ti
  have hlow : ∀ (i j : Fin (r + s)), j.val < i.val → dotF p (h i) (w j) % p = 0 := by
    intro i j hlt
    dsimp only [h, w]
    split
    · next hi =>
      have hj : j.val < r := by omega
      simp only [hj, ↓reduceDIte]
      exact hrankLow ⟨i.val, hi⟩ ⟨j.val, hj⟩ hlt
    · next hi =>
      split
      · next hj =>
        exact dotF_pullbackK_zero p K _ _ (fun t => hKorth t ⟨j.val, hj⟩)
      · next hj =>
        rw [dotF_pullbackK]
        let ti : Fin s := ⟨i.val - r, by omega⟩
        let tj : Fin s := ⟨j.val - r, by omega⟩
        have hcong := dotF_cong (p := p) (listVec (m := K.length) (annih.getD ti.val []))
          (projK p K (uVecs tj)) (listVec (m := K.length) (basis.getD tj.val []))
          (fun c => huProj tj c)
        rw [hcong]
        exact hBlow ti tj (by dsimp [ti, tj]; omega)
  have hspan : ∀ i : Fin (r + s), InSpanF p (D.map (wordVec p b alpha)) (w i) := by
    intro i
    dsimp only [w]
    split
    · next hlt => exact hrankSpan ⟨i.val, hlt⟩
    · next hge => exact huSpan ⟨i.val - r, by omega⟩
  have hcard := triangular_dual_card_le hp w h hdiag hlow (D.map (wordVec p b alpha)) hspan
  simpa using hcard

/-- Extend `NodeInv` by one step using `e ∈ D` and a valid `checkSpanStep` witness. -/
theorem nodeInv_extend {p b : Nat} (_hp : IsPrime p) (_hb : b % p ≠ 0)
    (alpha : List Nat) (K : List (List Nat)) (_hK : ∀ row ∈ K, row.length = alpha.length)
    (D : List Word) (basis annih : List (List Nat))
    (hinv : NodeInv p b alpha K D basis annih)
    (newBasis newAnnih : List Nat)
    (hnewLen : newBasis.length = K.length)
    (hnewDiag : dotF p (listVec (m := K.length) newAnnih) (listVec (m := K.length) newBasis) % p ≠ 0)
    (hnewOrth : ∀ t : Fin basis.length,
      dotF p (listVec (m := K.length) newAnnih) (listVec (m := K.length) (basis.getD t.val [])) % p = 0)
    (e : Word) (heD : e ∈ D) (shift : Nat)
    (diff : List Nat) (hdiff : ∀ c : Fin K.length,
      listVec (m := K.length) diff c % p = (b ^ shift * projK p K (wordVec p b alpha e) c) % p)
    (lam : Nat) (coords : List Nat)
    (hstep : checkSpanStep p K.length basis newBasis diff lam coords = true) :
    NodeInv p b alpha K D (basis ++ [newBasis]) (annih ++ [newAnnih]) := by
  obtain ⟨hlen, hBlens, hBdiag, hBlow, uVecs, huSpan, huProj⟩ := hinv
  unfold checkSpanStep at hstep
  simp only [Bool.and_eq_true, decide_eq_true_eq, bne_iff_ne, beq_iff_eq, List.all_eq_true] at hstep
  obtain ⟨⟨⟨⟨hlam, hclen⟩, htarLen⟩, hdiffLen⟩, hcoords⟩ := hstep
  refine ⟨by simp [hlen], ?_, ?_, ?_, ?_⟩
  · intro t
    have ht_bound : t.val < basis.length + 1 := by simpa using t.isLt
    by_cases hlt : t.val < basis.length
    · rw [getD_append_left _ _ _ _ hlt]; exact hBlens ⟨t.val, hlt⟩
    · have heq : t.val = basis.length := by omega
      rw [heq, getD_append_right _ _ _ _ (Nat.le_refl _), Nat.sub_self, List.getD_cons_zero]
      exact hnewLen
  · intro t
    have ht_bound : t.val < basis.length + 1 := by simpa using t.isLt
    by_cases hlt : t.val < basis.length
    · rw [getD_append_left _ _ _ _ hlt, getD_append_left _ _ _ _ (by omega)]
      exact hBdiag ⟨t.val, hlt⟩
    · have heq : t.val = basis.length := by omega
      rw [heq, getD_append_right _ _ _ _ (Nat.le_refl _),
          getD_append_right _ _ _ _ (by omega)]
      simp only [hlen, Nat.sub_self, List.getD_cons_zero]
      exact hnewDiag
  · intro t u htu
    have ht_bound : t.val < basis.length + 1 := by simpa using t.isLt
    by_cases hlt : t.val < basis.length
    · have hu_lt : u.val < basis.length := by omega
      rw [getD_append_left _ _ _ _ (by omega), getD_append_left _ _ _ _ hu_lt]
      exact hBlow ⟨t.val, hlt⟩ ⟨u.val, hu_lt⟩ htu
    · have heq : t.val = basis.length := by omega
      have hu_lt : u.val < basis.length := by omega
      rw [heq, getD_append_right _ _ _ _ (by omega), getD_append_left _ _ _ _ hu_lt]
      simp only [hlen, Nat.sub_self, List.getD_cons_zero]
      exact hnewOrth ⟨u.val, hu_lt⟩
  · let uNew : Fin alpha.length → Nat :=
      buildCombVec p (lam * b ^ shift) (wordVec p b alpha e) coords uVecs
    let uVecs' : Fin (basis ++ [newBasis]).length → Fin alpha.length → Nat := fun t =>
      if hlt : t.val < basis.length then uVecs ⟨t.val, hlt⟩ else uNew
    refine ⟨uVecs', ?_, ?_⟩
    · intro t
      dsimp only [uVecs']
      split
      · next hlt => exact huSpan ⟨t.val, hlt⟩
      · next _ =>
        exact buildCombVec_inSpan (lam * b ^ shift) (wordVec p b alpha e)
          (InSpanF_mem (List.mem_map.mpr ⟨e, heD, rfl⟩)) coords uVecs huSpan
    · intro t c
      have ht_bound : t.val < basis.length + 1 := by simpa using t.isLt
      dsimp only [uVecs']
      split
      · next hlt =>
        rw [getD_append_left _ _ _ _ hlt]
        exact huProj ⟨t.val, hlt⟩ c
      · next hge =>
        have heq : t.val = basis.length := by omega
        rw [heq, getD_append_right _ _ _ _ (Nat.le_refl _), Nat.sub_self, List.getD_cons_zero]
        dsimp only [uNew, projK]
        rw [dotF_buildCombVec]
        have hc := hcoords c (List.mem_finRange c)
        rw [zipWith_foldl_eq_finRange p coords basis c.val _ hclen] at hc
        have hfold_eq : (List.finRange basis.length).foldl
            (fun acc k => (acc + coords.getD k.val 0 * dotF p (listVec (K.get c)) (uVecs k)) % p)
            ((lam * b ^ shift * dotF p (listVec (K.get c)) (wordVec p b alpha e)) % p) % p =
            (List.finRange basis.length).foldl
            (fun acc k => (acc + coords.getD k.val 0 * (basis.getD k.val []).getD c.val 0) % p)
            ((lam * diff.getD c.val 0) % p) % p := by
          rw [foldl_add_mod p (List.finRange basis.length) _ ((lam * b ^ shift * _) % p)]
          rw [foldl_add_mod p (List.finRange basis.length) _ ((lam * _) % p)]
          have hinit_eq : (lam * b ^ shift * dotF p (listVec (K.get c)) (wordVec p b alpha e)) % p =
                          (lam * diff.getD c.val 0) % p := by
            have hd := hdiff c
            unfold listVec projK at hd
            rw [Nat.mul_mod lam (diff.getD c.val 0), hd, Nat.mul_mod_mod, Nat.mul_assoc]
            simp only [Nat.mod_mul_mod]
          have hsum_eq : (List.finRange basis.length).foldl
              (fun acc k => (acc + coords.getD k.val 0 * dotF p (listVec (K.get c)) (uVecs k)) % p) 0 =
              (List.finRange basis.length).foldl
              (fun acc k => (acc + coords.getD k.val 0 * (basis.getD k.val []).getD c.val 0) % p) 0 := by
            apply foldl_mod_eq
            intro k _
            have hpk : dotF p (listVec (K.get c)) (uVecs k) % p = (basis.getD k.val []).getD c.val 0 % p :=
              huProj k c
            rw [Nat.mul_mod (coords.getD k.val 0), hpk, ← Nat.mul_mod]
          rw [hinit_eq, hsum_eq]
        rw [hfold_eq]
        exact hc

-- ============================================================================
-- Combinatorial Pigeonhole Lemma for Peel Packing
-- ============================================================================

theorem card_le_of_inj_mem {α : Type} [DecidableEq α] (k : Nat) (L : List α)
    (f : Fin k → α) (hmem : ∀ i, f i ∈ L) (hinj : ∀ i j, f i = f j → i = j) :
    k ≤ L.length := by
  induction k generalizing L with
  | zero => exact Nat.zero_le _
  | succ n ih =>
    let last : Fin (n + 1) := ⟨n, by omega⟩
    have hlast : f last ∈ L := hmem last
    let L' := L.erase (f last)
    have hlen : L'.length + 1 = L.length := by
      have h1 : (L.erase (f last)).length = L.length - 1 := List.length_erase_of_mem hlast
      have hpos : 0 < L.length := List.length_pos_of_mem hlast
      dsimp [L']; omega
    let f' : Fin n → α := fun i => f ⟨i.val, by omega⟩
    have hmem' : ∀ i : Fin n, f' i ∈ L' := by
      intro i
      have hne : f' i ≠ f last := by
        intro heq
        have hEq := hinj ⟨i.val, by omega⟩ last heq
        have hVal : i.val = n := congrArg Fin.val hEq
        omega
      exact (List.mem_erase_of_ne hne).mpr (hmem ⟨i.val, by omega⟩)
    have hinj' : ∀ i j : Fin n, f' i = f' j → i = j := by
      intro i j heq
      have h1 : (⟨i.val, by omega⟩ : Fin (n + 1)) = ⟨j.val, by omega⟩ := hinj ⟨i.val, by omega⟩ ⟨j.val, by omega⟩ heq
      exact Fin.ext (by simpa using congrArg Fin.val h1)
    have hle := ih L' f' hmem' hinj'
    omega

theorem length_filter_split {α : Type} (L : List α) (pred : α → Bool) :
    (L.filter pred).length + (L.filter (fun x => !pred x)).length = L.length := by
  induction L with
  | nil => simp
  | cons a t ih =>
    cases hp : pred a <;> simp [hp] <;> omega

-- ============================================================================
-- Executable Boolean Verifier for PeelNode & ProofNode
-- ============================================================================

/-- Lockstep O(M) checker pairing each crossing interval with its corresponding CoverMap. -/
def checkCoverPairs (pred : (Nat × Nat) → CoverMap → Bool) :
    List (Nat × Nat) → List CoverMap → Bool
  | [], [] => true
  | p :: ps, cm :: cms => pred p cm && checkCoverPairs pred ps cms
  | _, _ => false

theorem checkCoverPairs_mem {pred : (Nat × Nat) → CoverMap → Bool}
    {ps : List (Nat × Nat)} {cms : List CoverMap}
    (h : checkCoverPairs pred ps cms = true)
    {p : Nat × Nat} (hmem : p ∈ ps) :
    ∃ cm, pred p cm = true := by
  induction ps generalizing cms with
  | nil => nomatch hmem
  | cons a rest ih =>
    cases cms with
    | nil => simp [checkCoverPairs] at h
    | cons cm cmrest =>
      simp only [checkCoverPairs, Bool.and_eq_true] at h
      rcases List.mem_cons.mp hmem with rfl | hrest
      · exact ⟨cm, h.1⟩
      · exact ih h.2 hrest

theorem utf8CharBytes_ge_one (c : Nat) : 1 ≤ utf8CharBytes c := by
  unfold utf8CharBytes
  split <;> try omega
  split <;> try omega
  split <;> omega

theorem utf8Len_ge_length (w : Word) : w.length ≤ utf8Len w := by
  unfold utf8Len
  suffices ∀ (L : Word) (acc : Nat), acc + L.length ≤ L.foldl (fun a c => a + utf8CharBytes c) acc by
    simpa using this w 0
  intro L
  induction L with
  | nil => intro acc; simp
  | cons c t ih =>
    intro acc
    simp only [List.foldl_cons, List.length_cons]
    have h1 := utf8CharBytes_ge_one c
    have h2 := ih (acc + utf8CharBytes c)
    omega

theorem array_getD_toArray {α : Type} (L : List α) (i : Nat) (d : α) :
    L.toArray.getD i d = L.getD i d := by
  unfold Array.getD
  by_cases hi : i < L.length
  · have ha : i < L.toArray.size := by simpa using hi
    simp only [ha, ↓reduceDIte, getD_eq_getElem L i d hi]
    rfl
  · have ha : ¬ i < L.toArray.size := by simpa using hi
    simp only [ha, ↓reduceDIte]
    unfold List.getD
    rw [List.getElem?_eq_none (by omega)]
    rfl

def capBound (cap : Option Nat) (n : Nat) : Nat :=
  match cap with | none => n | some L => L

def capLo (cap : Option Nat) (pos : Nat) : Nat :=
  match cap with | none => 0 | some L => pos + 1 - L

/-- Collect all eligible crossing intervals `(i, j)` of block `blk` across cut `reach`. -/
def eligibleCrossingPairs (progs : Corpus) (cap : Option Nat) (blk : Word)
    (reach : List Bool) (maxShared : List Nat) : List (Nat × Nat) :=
  let n := blk.length
  let capMax := capBound cap n
  let reachArr := reach.toArray
  let maxArr := maxShared.toArray
  (List.range n).flatMap fun i =>
    if reachArr.getD i false then
      let mj := min n (i + min (maxArr.getD i 0) capMax)
      let single :=
        if !reachArr.getD (i + 1) false && !isIneligibleSimple progs cap (slice blk i (i + 1)) then
          [(i, i + 1)]
        else []
      let multi :=
        if i + 2 ≤ mj then
          (List.range (mj + 1 - (i + 2))).flatMap fun d =>
            let j := i + 2 + d
            if !reachArr.getD j false && !isIneligibleSimple progs cap (slice blk i j) then
              [(i, j)]
            else []
        else []
      single ++ multi
    else []

theorem mem_eligibleCrossingPairs (progs : Corpus) (cap : Option Nat) (pidx : Nat)
    (blk : Word) (reach : List Bool) (maxShared : List Nat)
    (hmax : ∀ i < blk.length, reach.getD i false = true →
      checkMaxSharedAtIdx (buildSuffixIndex progs) progs pidx blk i (maxShared.getD i 0) = true)
    (i j : Nat) (hij : i < j) (hj : j ≤ blk.length)
    (hri : reach.getD i false = true) (hrj : reach.getD j false = false)
    (helig : Eligible progs cap (slice blk i j)) :
    (i, j) ∈ eligibleCrossingPairs progs cap blk reach maxShared := by
  unfold eligibleCrossingPairs
  dsimp only
  simp only [array_getD_toArray]
  rw [List.mem_flatMap]
  refine ⟨i, List.mem_range.mpr (by omega), ?_⟩
  simp only [hri, ↓reduceIte, List.mem_append]
  have hnot_simp : isIneligibleSimple progs cap (slice blk i j) = false := by
    cases h : isIneligibleSimple progs cap (slice blk i j)
    · rfl
    · exact absurd helig (not_eligible_of_isIneligibleSimple progs cap _ h)
  by_cases h1 : j = i + 1
  · left
    subst h1
    simp only [hrj, hnot_simp, Bool.not_false, Bool.and_self, ↓reduceIte, List.mem_singleton]
  · right
    have hge2 : j ≥ i + 2 := by omega
    have hlen2 : (slice blk i j).length ≥ 2 := by
      rw [slice_length blk i j (by omega) hj]; omega
    have hsh : SharedAcrossTwo progs (slice blk i j) := (helig.2.2 hlen2).1
    have hjle_max : j ≤ i + maxShared.getD i 0 := by
      by_cases hgt : j > i + maxShared.getD i 0
      · exfalso
        exact checkMaxSharedAtIdx_sound progs pidx blk i (maxShared.getD i 0) j
          (hmax i (by omega) hri) hgt hj hsh
      · omega
    have hjle_cap : j ≤ i + capBound cap blk.length := by
      cases cap with
      | none => simp only [capBound]; omega
      | some L =>
        have hcap_le := (helig.2.2 hlen2).2
        have hlen_le := utf8Len_ge_length (slice blk i j)
        rw [slice_length blk i j (by omega) hj] at hlen_le
        simp only [capBound]
        dsimp only at hcap_le
        omega
    have hmj : j ≤ min blk.length (i + min (maxShared.getD i 0) (capBound cap blk.length)) := by omega
    have hge2_mj : i + 2 ≤ min blk.length (i + min (maxShared.getD i 0) (capBound cap blk.length)) := by omega
    simp only [hge2_mj, ↓reduceIte]
    rw [List.mem_flatMap]
    refine ⟨j - (i + 2), List.mem_range.mpr (by omega), ?_⟩
    have hj_eq : i + 2 + (j - (i + 2)) = j := by omega
    rw [hj_eq]
    simp only [hrj, hnot_simp, Bool.not_false, Bool.and_self, ↓reduceIte, List.mem_singleton]

def checkMaxSharedReach (sidx : Array (List (Nat × Word))) (progs : Corpus) (pidx : Nat) (blk : Word)
    (reach : List Bool) (maxShared : List Nat) : Bool :=
  let reachArr := reach.toArray
  let maxArr := maxShared.toArray
  (List.range blk.length).all fun i =>
    if reachArr.getD i false then checkMaxSharedAtIdx sidx progs pidx blk i (maxArr.getD i 0) else true

def checkChildDual (p d : Nat) (basis : List (List Nat)) (newBasis newAnnih : List Nat) : Bool :=
  checkNonOrth p d newAnnih newBasis &&
  basis.all fun brow => checkOrth p d newAnnih brow

/-- Fast direct collector of all eligible `E_out(F)` strings covering `(blk, pos)`.
    Checks `fPerpAnnihs` in O(1) array-indexed prefix-phi BEFORE slicing! -/
def eOutCoversAt (progs : Corpus) (cap : Option Nat) (p b : Nat) (alpha : List Nat)
    (K : List (List Nat)) (sOut : List Nat) (fPerpAnnihs : List (List Nat))
    (blk : Word) (pos : Nat) (maxShared : List Nat) : List Word :=
  let n := blk.length
  let capMax := capBound cap n
  let lo := capLo cap pos
  let PArr := (computePrefixPhi p b alpha K blk).toArray
  let maxArr := maxShared.toArray
  if lo ≤ pos then
    (List.range (pos + 1 - lo)).flatMap fun di =>
      let i := lo + di
      let jlo := max (i + 2) (pos + 1)
      let mj := min n (i + min (maxArr.getD i 0) capMax)
      if jlo ≤ mj then
        let Pi := PArr.getD i []
        (List.range (mj + 1 - jlo)).filterMap fun dj =>
          let j := jlo + dj
          let diff := vecSubMod p (PArr.getD j []) Pi
          if fPerpAnnihs.all (fun a => decide (dotList p a diff % p == 0)) then
            let w := slice blk i j
            if !isIneligibleSimple progs cap w && w.any (fun c => sOut.contains c) then
              some w
            else none
          else none
      else []
  else []

theorem mem_eOutCoversAt (progs : Corpus) (cap : Option Nat) (p b : Nat) (hp : IsPrime p)
    (alpha : List Nat) (K : List (List Nat)) (hK : ∀ row ∈ K, row.length = alpha.length)
    (sOut : List Nat) (fPerpAnnihs : List (List Nat))
    (hfLen : ∀ a ∈ fPerpAnnihs, a.length = K.length)
    (pidx : Nat) (blk : Word) (pos : Nat) (hpos : pos < blk.length) (maxShared : List Nat)
    (hmax : ∀ i < blk.length, i ≤ pos → checkMaxSharedAtIdx (buildSuffixIndex progs) progs pidx blk i (maxShared.getD i 0) = true)
    (i j : Nat) (hi : i ≤ pos) (hjp : pos < j) (hj : j ≤ blk.length)
    (helig : Eligible progs cap (slice blk i j))
    (hlen2 : (slice blk i j).length ≥ 2)
    (hsout : (slice blk i j).any (fun c => sOut.contains c) = true)
    (horth : ∀ a ∈ fPerpAnnihs, dotF p (listVec (m := K.length) a) (projK p K (wordVec p b alpha (slice blk i j))) % p = 0) :
    slice blk i j ∈ eOutCoversAt progs cap p b alpha K sOut fPerpAnnihs blk pos maxShared := by
  unfold eOutCoversAt
  dsimp only
  simp only [array_getD_toArray]
  have hji2 : i + 2 ≤ j := by
    rw [slice_length blk i j (by omega) hj] at hlen2; omega
  have hsh : SharedAcrossTwo progs (slice blk i j) := (helig.2.2 hlen2).1
  have hjle_max : j ≤ i + maxShared.getD i 0 := by
    by_cases hgt : j > i + maxShared.getD i 0
    · exfalso
      exact checkMaxSharedAtIdx_sound progs pidx blk i (maxShared.getD i 0) j
        (hmax i (by omega) hi) hgt hj hsh
    · omega
  have hjle_cap : j ≤ i + capBound cap blk.length := by
    cases cap with
    | none => simp only [capBound]; omega
    | some L =>
      have hcap_le := (helig.2.2 hlen2).2
      have hlen_le := utf8Len_ge_length (slice blk i j)
      rw [slice_length blk i j (by omega) hj] at hlen_le
      simp only [capBound]
      dsimp only at hcap_le
      omega
  have hlo_le_i : capLo cap pos ≤ i := by
    cases cap with
    | none => simp only [capLo]; omega
    | some L =>
      simp only [capLo]
      simp only [capBound] at hjle_cap
      omega
  have hlo_le_pos : capLo cap pos ≤ pos := by omega
  simp only [hlo_le_pos, ↓reduceIte]
  rw [List.mem_flatMap]
  refine ⟨i - capLo cap pos, List.mem_range.mpr (by omega), ?_⟩
  have hi_eq : capLo cap pos + (i - capLo cap pos) = i := by omega
  rw [hi_eq]
  have hjlo_le_j : max (i + 2) (pos + 1) ≤ j := by omega
  have hmj_ge_j : j ≤ min blk.length (i + min (maxShared.getD i 0) (capBound cap blk.length)) := by omega
  have hjlo_le_mj : max (i + 2) (pos + 1) ≤ min blk.length (i + min (maxShared.getD i 0) (capBound cap blk.length)) := by omega
  simp only [hjlo_le_mj, ↓reduceIte]
  rw [List.mem_filterMap]
  refine ⟨j - max (i + 2) (pos + 1), List.mem_range.mpr (by omega), ?_⟩
  have hj_eq : max (i + 2) (pos + 1) + (j - max (i + 2) (pos + 1)) = j := by omega
  rw [hj_eq]
  have hnot_simp : isIneligibleSimple progs cap (slice blk i j) = false := by
    cases h : isIneligibleSimple progs cap (slice blk i j)
    · rfl
    · exact absurd helig (not_eligible_of_isIneligibleSimple progs cap _ h)
  have hall : fPerpAnnihs.all (fun a =>
      decide (dotList p a (vecSubMod p ((computePrefixPhi p b alpha K blk).getD j [])
                                        ((computePrefixPhi p b alpha K blk).getD i [])) % p == 0)) = true := by
    rw [List.all_eq_true]
    intro a ha
    simp only [decide_eq_true_eq, beq_iff_eq]
    have haLen := hfLen a ha
    have hli : ((computePrefixPhi p b alpha K blk).getD i []).length = K.length :=
      computePrefixPhi_entry_length p b alpha K blk i (by omega)
    have hlj : ((computePrefixPhi p b alpha K blk).getD j []).length = K.length :=
      computePrefixPhi_entry_length p b alpha K blk j hj
    have hdLen : (vecSubMod p ((computePrefixPhi p b alpha K blk).getD j [])
                              ((computePrefixPhi p b alpha K blk).getD i [])).length = K.length := by
      unfold vecSubMod; rw [List.length_zipWith, hlj, hli, Nat.min_self]
    rw [dotList_eq_dotF p K.length a _ haLen hdLen]
    have hcong := dotF_cong (p := p) (listVec (m := K.length) a)
      (listVec (m := K.length) (vecSubMod p ((computePrefixPhi p b alpha K blk).getD j [])
                                            ((computePrefixPhi p b alpha K blk).getD i [])))
      (fun t => (b ^ i * projK p K (wordVec p b alpha (slice blk i j)) t) % p)
      (fun t => by
        rw [vecSubMod_eq_scaled_phi p b hp alpha K hK blk i j (by omega) hj t, Nat.mod_mod])
    rw [hcong]
    unfold dotF
    have hscale : (List.finRange K.length).foldl
        (fun acc t => (acc + listVec (m := K.length) a t * ((b ^ i * projK p K (wordVec p b alpha (slice blk i j)) t) % p)) % p) 0 =
        (List.finRange K.length).foldl
        (fun acc t => (acc + b ^ i * (listVec (m := K.length) a t * projK p K (wordVec p b alpha (slice blk i j)) t)) % p) 0 := by
      apply foldl_mod_eq
      intro t _
      rw [Nat.mul_mod (listVec a t), Nat.mod_mod, ← Nat.mul_mod]
      have : listVec (m := K.length) a t * (b ^ i * projK p K (wordVec p b alpha (slice blk i j)) t) =
             b ^ i * (listVec (m := K.length) a t * projK p K (wordVec p b alpha (slice blk i j)) t) := by
        rw [← Nat.mul_assoc, Nat.mul_comm (listVec a t), Nat.mul_assoc]
      rw [this]
    rw [hscale, foldl_scale_mod, Nat.mul_mod]
    have hhorth : (List.finRange K.length).foldl (fun acc t => (acc + listVec (m := K.length) a t * projK p K (wordVec p b alpha (slice blk i j)) t) % p) 0 % p = 0 :=
      horth a ha
    rw [hhorth, Nat.mul_zero, Nat.zero_mod]
  simp only [hall, hnot_simp, hsout, Bool.not_false, Bool.and_self, ↓reduceIte]

/-- Weighted LP/fractional packing dual bound: `Σ wt_i ≤ Q * |L|`. -/
def sumWeights {α : Type} (items : List (List α × Nat)) : Nat :=
  items.foldl (fun acc p => acc + p.2) 0

def weightAt {α : Type} [BEq α] (e : α) (items : List (List α × Nat)) : Nat :=
  items.foldl (fun acc p => if p.1.contains e then acc + p.2 else acc) 0

theorem foldl_add_init {β : Type} (L : List β) (f : β → Nat) (init : Nat) :
    L.foldl (fun acc x => acc + f x) init = init + L.foldl (fun acc x => acc + f x) 0 := by
  induction L generalizing init with
  | nil => simp
  | cons a t ih =>
    simp only [List.foldl_cons, Nat.zero_add]
    rw [ih (init + f a), ih (f a)]
    omega

theorem foldl_cond_add_init {β : Type} (L : List β) (cond : β → Bool) (f : β → Nat) (init : Nat) :
    L.foldl (fun acc x => if cond x then acc + f x else acc) init =
    init + L.foldl (fun acc x => if cond x then acc + f x else acc) 0 := by
  induction L generalizing init with
  | nil => simp
  | cons a t ih =>
    simp only [List.foldl_cons]
    cases hc : cond a with
    | false => simp only [Bool.false_eq_true, ↓reduceIte]; exact ih init
    | true =>
      simp only [↓reduceIte, Nat.zero_add]
      rw [ih (init + f a), ih (f a)]
      omega

theorem sumWeights_filter_split {α : Type} (items : List (List α × Nat)) (pred : (List α × Nat) → Bool) :
    sumWeights items = sumWeights (items.filter pred) + sumWeights (items.filter (fun p => !pred p)) := by
  unfold sumWeights
  induction items with
  | nil => simp
  | cons a t ih =>
    cases hp : pred a with
    | true =>
      simp only [List.filter_cons, hp, Bool.not_true, Bool.false_eq_true, ↓reduceIte, List.foldl_cons, Nat.zero_add]
      rw [foldl_add_init t Prod.snd a.2, foldl_add_init (t.filter pred) Prod.snd a.2, ih]
      omega
    | false =>
      simp only [List.filter_cons, hp, Bool.not_false, Bool.false_eq_true, ↓reduceIte, List.foldl_cons, Nat.zero_add]
      rw [foldl_add_init t Prod.snd a.2, foldl_add_init (t.filter (fun p => !pred p)) Prod.snd a.2, ih]
      omega

theorem sumWeights_filter_eq_weightAt {α : Type} [BEq α] (e : α) (items : List (List α × Nat)) :
    sumWeights (items.filter (fun p => p.1.contains e)) = weightAt e items := by
  unfold sumWeights weightAt
  induction items with
  | nil => simp
  | cons a t ih =>
    cases hc : a.1.contains e with
    | false =>
      simp only [List.filter_cons, hc, Bool.false_eq_true, ↓reduceIte, List.foldl_cons]
      exact ih
    | true =>
      simp only [List.filter_cons, hc, ↓reduceIte, List.foldl_cons, Nat.zero_add]
      rw [foldl_add_init _ Prod.snd a.2, foldl_cond_add_init t (fun p => p.1.contains e) Prod.snd a.2, ih]

theorem weightAt_filter_le {α : Type} [BEq α] (e : α) (items : List (List α × Nat)) (pred : (List α × Nat) → Bool) :
    weightAt e (items.filter pred) ≤ weightAt e items := by
  unfold weightAt
  induction items with
  | nil => simp
  | cons a t ih =>
    cases hp : pred a with
    | false =>
      cases hc : a.1.contains e with
      | false =>
        simp only [List.filter_cons, hp, hc, Bool.false_eq_true, ↓reduceIte, List.foldl_cons]
        exact ih
      | true =>
        simp only [List.filter_cons, hp, hc, Bool.false_eq_true, ↓reduceIte, List.foldl_cons, Nat.zero_add]
        rw [foldl_cond_add_init t (fun p => p.1.contains e) Prod.snd a.2]
        omega
    | true =>
      cases hc : a.1.contains e with
      | false =>
        simp only [List.filter_cons, hp, hc, Bool.false_eq_true, ↓reduceIte, List.foldl_cons]
        exact ih
      | true =>
        simp only [List.filter_cons, hp, hc, ↓reduceIte, List.foldl_cons, Nat.zero_add]
        rw [foldl_cond_add_init (t.filter pred) (fun p => p.1.contains e) Prod.snd a.2]
        rw [foldl_cond_add_init t (fun p => p.1.contains e) Prod.snd a.2]
        omega

theorem weighted_card_bound (Q : Nat) (L : List Word) (items : List (List Word × Nat))
    (hcov : ∀ p ∈ items, ∃ e ∈ L, e ∈ p.1)
    (hbound : ∀ e ∈ L, weightAt e items ≤ Q) :
    sumWeights items ≤ Q * L.length := by
  induction L generalizing items with
  | nil =>
    cases items with
    | nil => simp [sumWeights]
    | cons a t =>
      obtain ⟨e, he, _⟩ := hcov a (List.mem_cons_self ..)
      exact nomatch he
  | cons e rest ih =>
    have hsplit := sumWeights_filter_split items (fun p => p.1.contains e)
    have hhit : sumWeights (items.filter (fun p => p.1.contains e)) ≤ Q := by
      rw [sumWeights_filter_eq_weightAt]
      exact hbound e (List.mem_cons_self ..)
    let miss := items.filter (fun p => !p.1.contains e)
    have hcov_miss : ∀ p ∈ miss, ∃ e' ∈ rest, e' ∈ p.1 := by
      intro p hp
      rw [List.mem_filter] at hp
      obtain ⟨e', heL, hep⟩ := hcov p hp.1
      rcases List.mem_cons.mp heL with rfl | hrest
      · have hc : p.1.contains e' = true := List.contains_iff_mem.mpr hep
        rw [hc] at hp; simp at hp
      · exact ⟨e', hrest, hep⟩
    have hbound_miss : ∀ e' ∈ rest, weightAt e' miss ≤ Q := by
      intro e' he'
      exact Nat.le_trans (weightAt_filter_le e' items _) (hbound e' (List.mem_cons_of_mem e he'))
    have hmiss_le : sumWeights miss ≤ Q * rest.length := ih miss hcov_miss hbound_miss
    simp only [List.length_cons, Nat.mul_add, Nat.mul_one]
    dsimp [miss] at hmiss_le
    omega

/-- Fast O(1)-average hash bucketing (1021 buckets) using first 8 chars + length. -/
def hashWord (w : Word) : Nat :=
  (w.take 8).foldl (fun acc c => (acc * 131 + c + 1) % 1021) (w.length % 1021)

def insertBuckets (L : List Word) (arr : Array (List Word)) : Array (List Word) :=
  match L with
  | [] => arr
  | w :: rest =>
    let h := hashWord w % 1021
    insertBuckets rest (arr.setIfInBounds h (w :: arr.getD h []))

def buildBuckets (L : List Word) : Array (List Word) :=
  insertBuckets L (Array.replicate 1021 [])

theorem insertBuckets_spec (L : List Word) (arr : Array (List Word)) (hsz : arr.size = 1021) :
    (insertBuckets L arr).size = 1021 ∧
    (∀ (idx : Nat) (x : Word), x ∈ arr.getD idx [] → x ∈ (insertBuckets L arr).getD idx []) ∧
    (∀ w ∈ L, w ∈ (insertBuckets L arr).getD (hashWord w % 1021) []) := by
  induction L generalizing arr with
  | nil =>
    exact ⟨hsz, fun _ _ hx => hx, fun _ hm => nomatch hm⟩
  | cons w rest ih =>
    let h := hashWord w % 1021
    have hh : h < arr.size := by have := Nat.mod_lt (hashWord w) (by omega : 0 < 1021); omega
    let arr1 := arr.setIfInBounds h (w :: arr.getD h [])
    have hsz1 : arr1.size = 1021 := by
      dsimp [arr1]; rw [array_setIfInBounds_size, hsz]
    obtain ⟨hszR, hmono, hmemR⟩ := ih arr1 hsz1
    refine ⟨hszR, ?_, ?_⟩
    · intro idx x hx
      apply hmono idx x
      dsimp [arr1]
      by_cases heq : h = idx
      · subst heq; rw [array_getD_setIfInBounds_self arr h _ [] hh]; exact List.mem_cons_of_mem w hx
      · rw [array_getD_setIfInBounds_ne arr h idx _ [] hh heq]; exact hx
    · intro u hu
      rcases List.mem_cons.mp hu with heq | hrest
      · subst heq
        apply hmono h u
        dsimp [arr1]
        rw [array_getD_setIfInBounds_self arr h _ [] hh]
        exact List.mem_cons_self ..
      · exact hmemR u hrest

theorem mem_buildBuckets (L : List Word) (w : Word) (hw : w ∈ L) :
    w ∈ (buildBuckets L).getD (hashWord w % 1021) [] :=
  (insertBuckets_spec L (Array.replicate 1021 []) (by simp)).2.2 w hw

def weightAtBuckets (w : Word) (bpairs : List (Array (List Word) × Nat)) : Nat :=
  let h := hashWord w % 1021
  bpairs.foldl (fun acc p => if (p.1.getD h []).contains w then acc + p.2 else acc) 0

theorem weightAt_le_weightAtBuckets (w : Word) (pairs : List (List Word × Nat)) :
    weightAt w pairs ≤ weightAtBuckets w (pairs.map fun p => (buildBuckets p.1, p.2)) := by
  unfold weightAt weightAtBuckets
  rw [List.foldl_map]
  suffices ∀ (L : List (List Word × Nat)) (a b : Nat), a ≤ b →
      L.foldl (fun acc p => if p.1.contains w then acc + p.2 else acc) a ≤
      L.foldl (fun acc p => if ((buildBuckets p.1).getD (hashWord w % 1021) []).contains w then acc + p.2 else acc) b from
    this pairs 0 0 (Nat.le_refl 0)
  intro L
  induction L with
  | nil => intro a b hab; exact hab
  | cons x t ih =>
    intro a b hab
    simp only [List.foldl_cons]
    cases hc : x.1.contains w with
    | false =>
      simp only [Bool.false_eq_true, ↓reduceIte]
      apply ih
      split <;> omega
    | true =>
      have hmem : w ∈ x.1 := List.contains_iff_mem.mp hc
      have hbc : ((buildBuckets x.1).getD (hashWord w % 1021) []).contains w = true :=
        List.contains_iff_mem.mpr (mem_buildBuckets x.1 w hmem)
      simp only [hbc, ↓reduceIte]
      exact ih (a + x.2) (b + x.2) (by omega)

def checkFractionalDual (Q : Nat) (pairs : List (List Word × Nat)) : Bool :=
  let bpairs := pairs.map fun p => (buildBuckets p.1, p.2)
  decide (Q ≥ 1) &&
  pairs.all fun (s, _) =>
    s.all fun w => decide (weightAtBuckets w bpairs ≤ Q)

theorem checkFractionalDual_sound (Q : Nat) (pairs : List (List Word × Nat))
    (h : checkFractionalDual Q pairs = true) (w : Word) :
    weightAt w pairs ≤ Q := by
  unfold checkFractionalDual at h
  simp only [Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at h
  by_cases hex : ∃ p ∈ pairs, w ∈ p.1
  · obtain ⟨p, hp, hwp⟩ := hex
    exact Nat.le_trans (weightAt_le_weightAtBuckets w pairs) (h.2 p hp w hwp)
  · have hzero : weightAt w pairs = 0 := by
      unfold weightAt
      have : ∀ (L : List (List Word × Nat)), (∀ p ∈ L, w ∉ p.1) →
          L.foldl (fun acc p => if p.1.contains w then acc + p.2 else acc) 0 = 0 := by
        intro L hnot
        induction L with
        | nil => rfl
        | cons a t ih =>
          simp only [List.foldl_cons]
          have hna : a.1.contains w = false := by
            cases hc : a.1.contains w
            · rfl
            · exact absurd (List.contains_iff_mem.mp hc) (hnot a (List.mem_cons_self ..))
          rw [hna]
          exact ih (fun p hp => hnot p (List.mem_cons_of_mem a hp))
      exact this pairs (fun p hp hwp => hex ⟨p, hp, hwp⟩)
    omega

def checkPairwiseDisjoint (sets : List (List Word)) : Bool :=
  let bsets := (sets.map buildBuckets).toArray
  (List.finRange sets.length).all fun i =>
    let si := sets.getD i.val []
    si.all fun w =>
      let h := hashWord w % 1021
      (List.finRange i.val).all fun j =>
        !((bsets.getD j.val #[]).getD h []).contains w

theorem checkPairwiseDisjoint_sound (sets : List (List Word))
    (h : checkPairwiseDisjoint sets = true) (i j : Fin sets.length) (hne : i ≠ j)
    (w : Word) (hi : w ∈ sets.getD i.val []) (hj : w ∈ sets.getD j.val []) : False := by
  unfold checkPairwiseDisjoint at h
  dsimp only at h
  simp only [array_getD_toArray, List.all_eq_true, Bool.not_eq_true'] at h
  have hlt_or : j.val < i.val ∨ i.val < j.val := by
    have : i.val ≠ j.val := fun eq => hne (Fin.ext eq)
    omega
  rcases hlt_or with hlt | hlt
  · have h1 := h i (List.mem_finRange i) w hi ⟨j.val, hlt⟩ (List.mem_finRange _)
    have hbj : (sets.map buildBuckets).getD j.val #[] = buildBuckets (sets.getD j.val []) := by
      rw [getD_eq_getElem _ _ _ (by simp), getD_eq_getElem sets j.val [] j.isLt]
      simp
    rw [hbj] at h1
    have h2 : ((buildBuckets (sets.getD j.val [])).getD (hashWord w % 1021) []).contains w = true :=
      List.contains_iff_mem.mpr (mem_buildBuckets _ w hj)
    rw [h2] at h1; exact Bool.noConfusion h1
  · have h1 := h j (List.mem_finRange j) w hj ⟨i.val, hlt⟩ (List.mem_finRange _)
    have hbi : (sets.map buildBuckets).getD i.val #[] = buildBuckets (sets.getD i.val []) := by
      rw [getD_eq_getElem _ _ _ (by simp), getD_eq_getElem sets i.val [] i.isLt]
      simp
    rw [hbi] at h1
    have h2 : ((buildBuckets (sets.getD i.val [])).getD (hashWord w % 1021) []).contains w = true :=
      List.contains_iff_mem.mpr (mem_buildBuckets _ w hi)
    rw [h2] at h1; exact Bool.noConfusion h1

/-- Size helper: element of `inChildren` has strictly smaller `sizeOf` than `peelBranch`. -/
theorem sizeOf_peelChild_lt {loc pos maxShared inChildren coverMaps outChild}
    {nb na : List Nat} {ch : PeelNode} (hmem : (nb, na, ch) ∈ inChildren) :
    sizeOf ch < sizeOf (PeelNode.peelBranch loc pos maxShared inChildren coverMaps outChild) := by
  have h1 : sizeOf (nb, na, ch) < sizeOf inChildren := List.sizeOf_lt_of_mem hmem
  simp only [PeelNode.peelBranch.sizeOf_spec, Prod.mk.sizeOf_spec] at *
  omega

theorem sizeOf_proofChild_lt {loc reach maxShared children coverMaps}
    {nb na : List Nat} {ch : ProofNode} (hmem : (nb, na, ch) ∈ children) :
    sizeOf ch < sizeOf (ProofNode.branchNode loc reach maxShared children coverMaps) := by
  have h1 : sizeOf (nb, na, ch) < sizeOf children := List.sizeOf_lt_of_mem hmem
  simp only [ProofNode.branchNode.sizeOf_spec, Prod.mk.sizeOf_spec] at *
  omega

/-- Check forced block validity plus optional sub-alphabet membership (for component splits). -/
def checkBlockAllowed (sidx : Array (List (Nat × Word))) (progs : Corpus)
    (af : Option (List Nat)) (loc : BlockLoc) : Bool :=
  checkForcedBlockIdx sidx progs loc &&
  match af with
  | none => true
  | some chars => (loc.word progs).all (fun c => chars.contains c)

/-- Verify a `PeelNode` inside an outer `spare = 0` context. -/
def verifyPeelNode (sidx : Array (List (Nat × Word))) (progs : Corpus) (cap : Option Nat)
    (af : Option (List Nat)) (p b refutes rIn : Nat)
    (alpha : List Nat) (K : List (List Nat)) (sOut : List Nat) (fPerpAnnihs : List (List Nat))
    (alphaIn : List Nat) (KIn : List (List Nat))
    (basisIn annihIn : List (List Nat)) (fOut : List (BlockLoc × Nat)) : PeelNode → Bool
  | PeelNode.dualLeaf packing =>
    decide (rIn + basisIn.length + packing.length > refutes) &&
    (packing.all fun occ =>
      let blk := occ.loc.word progs
      checkBlockAllowed sidx progs af occ.loc &&
      decide (occ.pos < blk.length) &&
      (sOut.contains (blk.getD occ.pos 0) || fOut.contains (occ.loc, occ.pos)) &&
      (List.range (occ.pos + 1)).all fun i =>
        checkMaxSharedAtIdx sidx progs occ.loc.pidx blk i (occ.maxShared.getD i 0)) &&
    let covSets := packing.map fun occ =>
      eOutCoversAt progs cap p b alpha K sOut fPerpAnnihs (occ.loc.word progs) occ.pos occ.maxShared
    checkPairwiseDisjoint covSets
  | PeelNode.fracDualLeaf Q weighted =>
    let totalW := weighted.foldl (fun acc p => acc + p.2) 0
    decide (Q ≥ 1) &&
    decide (rIn + basisIn.length ≤ refutes → Q * (refutes - (rIn + basisIn.length)) < totalW) &&
    (weighted.all fun p =>
      let occ := p.1
      let blk := occ.loc.word progs
      checkBlockAllowed sidx progs af occ.loc &&
      decide (occ.pos < blk.length) &&
      (sOut.contains (blk.getD occ.pos 0) || fOut.contains (occ.loc, occ.pos)) &&
      (List.range (occ.pos + 1)).all fun i =>
        checkMaxSharedAtIdx sidx progs occ.loc.pidx blk i (occ.maxShared.getD i 0)) &&
    let covPairs := weighted.map fun item =>
      (eOutCoversAt progs cap p b alpha K sOut fPerpAnnihs (item.1.loc.word progs) item.1.pos item.1.maxShared, item.2)
    checkFractionalDual Q covPairs
  | PeelNode.peelBranch loc pos maxShared inChildren coverMaps outChild =>
    let blk := loc.word progs
    let dIn := KIn.length
    checkBlockAllowed sidx progs af loc &&
    decide (pos < blk.length) &&
    !sOut.contains (blk.getD pos 0) &&
    ((List.range (pos + 1)).all fun i =>
      checkMaxSharedAtIdx sidx progs loc.pidx blk i (maxShared.getD i 0)) &&
    (inChildren.attach.all fun ⟨(nb, na, ch), hmem⟩ =>
      have : sizeOf ch < 1 + sizeOf loc + pos + sizeOf maxShared + sizeOf inChildren + sizeOf coverMaps + sizeOf outChild := by
        have hlt := sizeOf_peelChild_lt (loc := loc) (pos := pos) (maxShared := maxShared) (inChildren := inChildren) (coverMaps := coverMaps) (outChild := outChild) hmem
        simp only [PeelNode.peelBranch.sizeOf_spec] at hlt
        exact hlt
      checkChildDual p dIn basisIn nb na &&
      verifyPeelNode sidx progs cap af p b refutes rIn alpha K sOut fPerpAnnihs alphaIn KIn
        (basisIn ++ [nb]) (annihIn ++ [na]) fOut ch) &&
    (let reach := (List.range (blk.length + 1)).map (fun k => decide (k ≤ pos))
     let pairs := eligibleCrossingPairs progs cap blk reach maxShared
     let PIn := computePrefixPhi p b alphaIn KIn blk
     let inPairs := pairs.filter fun (i, j) => (slice blk i j).all (fun c => !sOut.contains c)
     checkCoverPairs (fun (i, j) cm =>
       match inChildren[cm.childIdx]? with
       | none => false
       | some (nb, _, _) =>
         let diff := vecSubMod p (PIn.getD j []) (PIn.getD i [])
         checkSpanStep p dIn basisIn nb diff cm.lam cm.coords) inPairs coverMaps) &&
    (let eout := eOutCoversAt progs cap p b alpha K sOut fPerpAnnihs blk pos maxShared
     match outChild with
     | none => eout.isEmpty
     | some oc =>
       verifyPeelNode sidx progs cap af p b refutes rIn alpha K sOut fPerpAnnihs alphaIn KIn
         basisIn annihIn ((loc, pos) :: fOut) oc)
termination_by node => sizeOf node

/-- Soundness of `verifyPeelNode` (generalized to any eligible dictionary `D` parsing all allowed forced blocks). -/
theorem verifyPeelNode_sound (progs : Corpus) (cap : Option Nat) (af : Option (List Nat))
    (p b refutes rIn : Nat) (hp : IsPrime p) (hb : b % p ≠ 0)
    (alpha : List Nat) (K : List (List Nat)) (hK : ∀ row ∈ K, row.length = alpha.length)
    (sOut : List Nat) (fPerpAnnihs : List (List Nat)) (hfLen : ∀ a ∈ fPerpAnnihs, a.length = K.length)
    (alphaIn : List Nat) (KIn : List (List Nat)) (hKIn : ∀ row ∈ KIn, row.length = alphaIn.length)
    (D : List Word)
    (hElig : ∀ e ∈ D, Eligible progs cap e)
    (hBlkParse : ∀ loc, checkBlockAllowed (buildSuffixIndex progs) progs af loc = true → Parses D (loc.word progs))
    (hDlen : D.length ≤ refutes)
    (hD_orth : ∀ e ∈ D, ∀ a ∈ fPerpAnnihs,
      dotF p (listVec (m := K.length) a) (projK p K (wordVec p b alpha e)) % p = 0)
    (hD_nosout : ∀ c ∈ sOut, [c] ∉ D)
    (rankVecsIn rankDualsIn : List (List Nat))
    (hrIn_len : rankVecsIn.length = rIn)
    (hrIn_dlen : rankVecsIn.length = rankDualsIn.length)
    (hrIn_span : ∀ i : Fin rankVecsIn.length,
      InSpanF p ((D.filter (fun e => e.all (fun c => !sOut.contains c))).map (wordVec p b alphaIn))
        (listVec (m := alphaIn.length) (rankVecsIn.getD i.val [])))
    (hrIn_diag : ∀ i : Fin rankVecsIn.length,
      dotF p (listVec (m := alphaIn.length) (rankDualsIn.getD i.val []))
             (listVec (m := alphaIn.length) (rankVecsIn.getD i.val [])) % p ≠ 0)
    (hrIn_low : ∀ (i j : Fin rankVecsIn.length), j.val < i.val →
      dotF p (listVec (m := alphaIn.length) (rankDualsIn.getD i.val []))
             (listVec (m := alphaIn.length) (rankVecsIn.getD j.val [])) % p = 0)
    (hKIn_orth : ∀ (t : Fin KIn.length) (i : Fin rankVecsIn.length),
      dotF p (listVec (m := alphaIn.length) (KIn.get t))
             (listVec (m := alphaIn.length) (rankVecsIn.getD i.val [])) % p = 0)
    (node : PeelNode) (basisIn annihIn : List (List Nat)) (fOut : List (BlockLoc × Nat))
    (hinvIn : NodeInv p b alphaIn KIn (D.filter (fun e => e.all (fun c => !sOut.contains c))) basisIn annihIn)
    (hfOut : ∀ pair ∈ fOut, ∃ i j, i ≤ pair.2 ∧ pair.2 < j ∧ j ≤ (pair.1.word progs).length ∧
      slice (pair.1.word progs) i j ∈ D ∧ (slice (pair.1.word progs) i j).any (fun c => sOut.contains c) = true)
    (hchk : verifyPeelNode (buildSuffixIndex progs) progs cap af p b refutes rIn alpha K sOut fPerpAnnihs alphaIn KIn
              basisIn annihIn fOut node = true) :
    False := by
  let isIn : Word → Bool := fun e => e.all (fun c => !sOut.contains c)
  let D_in := D.filter isIn
  let D_out := D.filter (fun e => !isIn e)
  have hsplit : D_in.length + D_out.length = D.length := length_filter_split D isIn
  have hnot_isIn : ∀ e, (!isIn e) = e.any (fun c => sOut.contains c) := by
    intro e
    dsimp [isIn]
    induction e with
    | nil => simp
    | cons x xs ih =>
      simp only [List.all_cons, List.any_cons, Bool.not_and, Bool.not_not, ih]
  match node with
  | PeelNode.dualLeaf packing =>
    unfold verifyPeelNode at hchk
    simp only [Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at hchk
    obtain ⟨⟨hgt, hpackAll⟩, hdisj⟩ := hchk
    have hDin_ge : rIn + basisIn.length ≤ D_in.length := by
      have h1 := combined_dim_bound p b hp alphaIn KIn D_in rankVecsIn rankDualsIn
        hrIn_dlen hrIn_span hrIn_diag hrIn_low hKIn_orth basisIn annihIn hinvIn
      omega
    have hex_cover : ∀ idx : Fin packing.length, ∃ e : Word,
        e ∈ D_out ∧ e ∈ eOutCoversAt progs cap p b alpha K sOut fPerpAnnihs
          ((packing[idx.val]).loc.word progs) (packing[idx.val]).pos (packing[idx.val]).maxShared := by
      intro idx
      let occ := packing[idx.val]
      have hocc := hpackAll occ (List.getElem_mem idx.isLt)
      obtain ⟨⟨⟨hblk, hpos⟩, hcond⟩, hmax⟩ := hocc
      have hmax' : ∀ i < (occ.loc.word progs).length, i ≤ occ.pos →
          checkMaxSharedAtIdx (buildSuffixIndex progs) progs occ.loc.pidx (occ.loc.word progs) i (occ.maxShared.getD i 0) = true := by
        intro i _ hip
        exact hmax i (List.mem_range.mpr (by omega))
      have hex_e : ∃ i j, i ≤ occ.pos ∧ occ.pos < j ∧ j ≤ (occ.loc.word progs).length ∧
          slice (occ.loc.word progs) i j ∈ D ∧
          (slice (occ.loc.word progs) i j).any (fun c => sOut.contains c) = true := by
        simp only [Bool.or_eq_true] at hcond
        rcases hcond with hsout_ch | hfout_mem
        · have hparse := hBlkParse occ.loc hblk
          obtain ⟨i, j, hi, hjp, hj, heD⟩ :=
            parses_covers_pos D (occ.loc.word progs) hparse (fun e he => (hElig e he).1) occ.pos hpos
          refine ⟨i, j, hi, hjp, hj, heD, ?_⟩
          rw [List.any_eq_true]
          have hch_mem : (occ.loc.word progs).getD occ.pos 0 ∈ slice (occ.loc.word progs) i j := by
            unfold slice
            have hidx : occ.pos - i < (((occ.loc.word progs).drop i).take (j - i)).length := by
              rw [List.length_take, List.length_drop]; omega
            have hget : (((occ.loc.word progs).drop i).take (j - i))[occ.pos - i]'hidx =
                        (occ.loc.word progs).getD occ.pos 0 := by
              rw [List.getElem_take, List.getElem_drop, getD_eq_getElem _ _ _ hpos]
              congr 1; omega
            rw [← hget]
            exact List.getElem_mem hidx
          exact ⟨(occ.loc.word progs).getD occ.pos 0, hch_mem, hsout_ch⟩
        · exact hfOut (occ.loc, occ.pos) (List.contains_iff_mem.mp hfout_mem)
      obtain ⟨i, j, hi, hjp, hj, heD, heAny⟩ := hex_e
      let e := slice (occ.loc.word progs) i j
      have heLen2 : e.length ≥ 2 := by
        have hlen_ge1 : e.length ≥ 1 := (hElig e heD).1
        by_cases h1 : e.length = 1
        · exfalso
          cases heq : e with
          | nil => simp [heq] at h1
          | cons c rest =>
            cases rest with
            | nil =>
              have hc_in : c ∈ sOut := by
                change e.any (fun c => sOut.contains c) = true at heAny
                rw [heq] at heAny
                simp only [List.any_cons, List.any_nil, Bool.or_false] at heAny
                exact List.contains_iff_mem.mp heAny
              exact hD_nosout c hc_in (heq ▸ heD)
            | cons _ _ => simp [heq] at h1
        · omega
      have heDout : e ∈ D_out := by
        dsimp [D_out]
        rw [List.mem_filter]
        exact ⟨heD, by rw [hnot_isIn]; exact heAny⟩
      have heCov := mem_eOutCoversAt progs cap p b hp alpha K hK sOut fPerpAnnihs hfLen
        occ.loc.pidx (occ.loc.word progs) occ.pos hpos occ.maxShared hmax' i j hi hjp hj
        (hElig e heD) heLen2 heAny (hD_orth e heD)
      exact ⟨e, heDout, heCov⟩
    let f : Fin packing.length → Word := fun idx => Classical.choose (hex_cover idx)
    have hf_spec : ∀ idx, f idx ∈ D_out ∧ f idx ∈ eOutCoversAt progs cap p b alpha K sOut fPerpAnnihs
        ((packing[idx.val]).loc.word progs) (packing[idx.val]).pos (packing[idx.val]).maxShared :=
      fun idx => Classical.choose_spec (hex_cover idx)
    have hf_inj : ∀ i j : Fin packing.length, f i = f j → i = j := by
      intro i j heq
      by_cases hne : i = j
      · exact hne
      · exfalso
        let covSets := packing.map fun occ =>
          eOutCoversAt progs cap p b alpha K sOut fPerpAnnihs (occ.loc.word progs) occ.pos occ.maxShared
        have hclen : covSets.length = packing.length := by simp [covSets]
        let i' : Fin covSets.length := ⟨i.val, by omega⟩
        let j' : Fin covSets.length := ⟨j.val, by omega⟩
        have hi' : f i ∈ covSets.getD i'.val [] := by
          rw [getD_eq_getElem _ _ _ i'.isLt]
          simpa [covSets, i'] using (hf_spec i).2
        have hj' : f i ∈ covSets.getD j'.val [] := by
          rw [getD_eq_getElem _ _ _ j'.isLt, heq]
          simpa [covSets, j'] using (hf_spec j).2
        exact checkPairwiseDisjoint_sound covSets hdisj i' j'
          (fun h => hne (Fin.ext (by simpa using congrArg Fin.val h))) (f i) hi' hj'
    have hDout_ge : packing.length ≤ D_out.length :=
      card_le_of_inj_mem packing.length D_out f (fun i => (hf_spec i).1) hf_inj
    omega

  | PeelNode.fracDualLeaf Q weighted =>
    unfold verifyPeelNode at hchk
    simp only [Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at hchk
    obtain ⟨⟨⟨hQ, hgt⟩, hwAll⟩, hfrac⟩ := hchk
    have hDin_ge : rIn + basisIn.length ≤ D_in.length := by
      have h1 := combined_dim_bound p b hp alphaIn KIn D_in rankVecsIn rankDualsIn
        hrIn_dlen hrIn_span hrIn_diag hrIn_low hKIn_orth basisIn annihIn hinvIn
      omega
    let covPairs := weighted.map fun item =>
      (eOutCoversAt progs cap p b alpha K sOut fPerpAnnihs (item.1.loc.word progs) item.1.pos item.1.maxShared, item.2)
    have hcov : ∀ item ∈ covPairs, ∃ e ∈ D_out, e ∈ item.1 := by
      intro item hmem
      rw [List.mem_map] at hmem
      obtain ⟨⟨occ, wt⟩, hocc_mem, rfl⟩ := hmem
      have hocc := hwAll (occ, wt) hocc_mem
      dsimp only at hocc
      obtain ⟨⟨⟨hblk, hpos⟩, hcond⟩, hmax⟩ := hocc
      have hmax' : ∀ i < (occ.loc.word progs).length, i ≤ occ.pos →
          checkMaxSharedAtIdx (buildSuffixIndex progs) progs occ.loc.pidx (occ.loc.word progs) i (occ.maxShared.getD i 0) = true := by
        intro i _ hip; exact hmax i (List.mem_range.mpr (by omega))
      have hex_e : ∃ i j, i ≤ occ.pos ∧ occ.pos < j ∧ j ≤ (occ.loc.word progs).length ∧
          slice (occ.loc.word progs) i j ∈ D ∧
          (slice (occ.loc.word progs) i j).any (fun c => sOut.contains c) = true := by
        simp only [Bool.or_eq_true] at hcond
        rcases hcond with hsout_ch | hfout_mem
        · have hparse := hBlkParse occ.loc hblk
          obtain ⟨i, j, hi, hjp, hj, heD⟩ :=
            parses_covers_pos D (occ.loc.word progs) hparse (fun e he => (hElig e he).1) occ.pos hpos
          refine ⟨i, j, hi, hjp, hj, heD, ?_⟩
          rw [List.any_eq_true]
          have hch_mem : (occ.loc.word progs).getD occ.pos 0 ∈ slice (occ.loc.word progs) i j := by
            unfold slice
            have hidx : occ.pos - i < (((occ.loc.word progs).drop i).take (j - i)).length := by
              rw [List.length_take, List.length_drop]; omega
            have hget : (((occ.loc.word progs).drop i).take (j - i))[occ.pos - i]'hidx =
                        (occ.loc.word progs).getD occ.pos 0 := by
              rw [List.getElem_take, List.getElem_drop, getD_eq_getElem _ _ _ hpos]
              congr 1; omega
            rw [← hget]; exact List.getElem_mem hidx
          exact ⟨(occ.loc.word progs).getD occ.pos 0, hch_mem, hsout_ch⟩
        · exact hfOut (occ.loc, occ.pos) (List.contains_iff_mem.mp hfout_mem)
      obtain ⟨i, j, hi, hjp, hj, heD, heAny⟩ := hex_e
      let e := slice (occ.loc.word progs) i j
      have heLen2 : e.length ≥ 2 := by
        have hlen_ge1 : e.length ≥ 1 := (hElig e heD).1
        by_cases h1 : e.length = 1
        · exfalso
          cases heq : e with
          | nil => simp [heq] at h1
          | cons c rest =>
            cases rest with
            | nil =>
              have hc_in : c ∈ sOut := by
                change e.any (fun c => sOut.contains c) = true at heAny
                rw [heq] at heAny
                simp only [List.any_cons, List.any_nil, Bool.or_false] at heAny
                exact List.contains_iff_mem.mp heAny
              exact hD_nosout c hc_in (heq ▸ heD)
            | cons _ _ => simp [heq] at h1
        · omega
      have heDout : e ∈ D_out := by
        dsimp [D_out]; rw [List.mem_filter]
        exact ⟨heD, by rw [hnot_isIn]; exact heAny⟩
      have heCov := mem_eOutCoversAt progs cap p b hp alpha K hK sOut fPerpAnnihs hfLen
        occ.loc.pidx (occ.loc.word progs) occ.pos hpos occ.maxShared hmax' i j hi hjp hj
        (hElig e heD) heLen2 heAny (hD_orth e heD)
      exact ⟨e, heDout, heCov⟩
    have hsum_eq : sumWeights covPairs = weighted.foldl (fun acc p => acc + p.2) 0 := by
      unfold sumWeights; dsimp [covPairs]
      rw [List.foldl_map]
    have hbd := weighted_card_bound Q D_out covPairs hcov
      (fun e _ => checkFractionalDual_sound Q covPairs hfrac e)
    rw [hsum_eq] at hbd
    have hrem : D_out.length ≤ refutes - (rIn + basisIn.length) := by omega
    have hmul : Q * D_out.length ≤ Q * (refutes - (rIn + basisIn.length)) := Nat.mul_le_mul_left Q hrem
    have hle_ref : rIn + basisIn.length ≤ refutes := by omega
    have hstrict := hgt hle_ref
    omega

  | PeelNode.peelBranch loc pos maxShared inChildren coverMaps outChild =>
    unfold verifyPeelNode at hchk
    simp only [Bool.and_eq_true, decide_eq_true_eq, Bool.not_eq_true', List.all_eq_true] at hchk
    obtain ⟨⟨⟨⟨⟨⟨hblk, hpos⟩, _⟩, hmax⟩, hInCh⟩, hInPairs⟩, hOutChk⟩ := hchk
    have hparse := hBlkParse loc hblk
    obtain ⟨i, j, hi, hjp, hj, heD⟩ :=
      parses_covers_pos D (loc.word progs) hparse (fun e he => (hElig e he).1) pos hpos
    let e := slice (loc.word progs) i j
    have hmax' : ∀ k < (loc.word progs).length, k ≤ pos →
        checkMaxSharedAtIdx (buildSuffixIndex progs) progs loc.pidx (loc.word progs) k (maxShared.getD k 0) = true := by
      intro k _ hkp; exact hmax k (List.mem_range.mpr (by omega))
    by_cases hEin : isIn e = true
    · let reach := (List.range ((loc.word progs).length + 1)).map (fun k => decide (k ≤ pos))
      have hri : reach.getD i false = true := by
        dsimp [reach]; rw [getD_eq_getElem _ _ _ (by simp; omega)]; simp [hi]
      have hrj : reach.getD j false = false := by
        dsimp [reach]; rw [getD_eq_getElem _ _ _ (by simp; omega)]; simp; omega
      have hmaxR : ∀ k < (loc.word progs).length, reach.getD k false = true →
          checkMaxSharedAtIdx (buildSuffixIndex progs) progs loc.pidx (loc.word progs) k (maxShared.getD k 0) = true := by
        intro k hk hrk
        dsimp [reach] at hrk
        rw [getD_eq_getElem _ _ _ (by simp; omega)] at hrk
        simp at hrk; exact hmax' k hk hrk
      have hmemP := mem_eligibleCrossingPairs progs cap loc.pidx (loc.word progs) reach maxShared hmaxR
        i j (by omega) hj hri hrj (hElig e heD)
      have hmemIn : (i, j) ∈ (eligibleCrossingPairs progs cap (loc.word progs) reach maxShared).filter
          (fun (a, c) => (slice (loc.word progs) a c).all (fun ch => !sOut.contains ch)) := by
        rw [List.mem_filter]; exact ⟨hmemP, hEin⟩
      obtain ⟨cm, hmap⟩ := checkCoverPairs_mem hInPairs hmemIn
      dsimp only at hmap
      cases hch : inChildren[cm.childIdx]? with
      | none => rw [hch] at hmap; exact Bool.noConfusion hmap
      | some triple =>
        obtain ⟨nb, na, ch⟩ := triple
        rw [hch] at hmap
        dsimp only at hmap
        have hch_mem : (nb, na, ch) ∈ inChildren := List.mem_of_getElem? hch
        have hch_ok := hInCh ⟨(nb, na, ch), hch_mem⟩ (List.mem_attach _ _)
        obtain ⟨hdual, hrec⟩ := hch_ok
        unfold checkChildDual at hdual
        simp only [Bool.and_eq_true, List.all_eq_true] at hdual
        have hno := checkNonOrth_sound p KIn.length na nb hdual.1
        have horth : ∀ t : Fin basisIn.length,
            dotF p (listVec (m := KIn.length) na) (listVec (m := KIn.length) (basisIn.getD t.val [])) % p = 0 := by
          intro t
          exact (checkOrth_sound p KIn.length na _ (hdual.2 _ (getD_mem_of_lt basisIn t.val [] t.isLt))).2.2
        have heDin : e ∈ D_in := by
          dsimp [D_in]; rw [List.mem_filter]; exact ⟨heD, hEin⟩
        have hinvIn' := nodeInv_extend hp hb alphaIn KIn hKIn D_in basisIn annihIn hinvIn
          nb na hno.2.1 hno.2.2 horth e heDin i
          (vecSubMod p ((computePrefixPhi p b alphaIn KIn (loc.word progs)).getD j [])
                       ((computePrefixPhi p b alphaIn KIn (loc.word progs)).getD i []))
          (fun c => vecSubMod_eq_scaled_phi p b hp alphaIn KIn hKIn (loc.word progs) i j (by omega) hj c)
          cm.lam cm.coords hmap
        have _hlt_ch : sizeOf ch < sizeOf (PeelNode.peelBranch loc pos maxShared inChildren coverMaps outChild) :=
          sizeOf_peelChild_lt hch_mem
        exact verifyPeelNode_sound progs cap af p b refutes rIn hp hb alpha K hK sOut fPerpAnnihs hfLen
          alphaIn KIn hKIn D hElig hBlkParse hDlen hD_orth hD_nosout rankVecsIn rankDualsIn
          hrIn_len hrIn_dlen hrIn_span hrIn_diag hrIn_low hKIn_orth
          ch (basisIn ++ [nb]) (annihIn ++ [na]) fOut hinvIn' hfOut hrec
    · have heAny : e.any (fun c => sOut.contains c) = true := by
        rw [← hnot_isIn]
        cases h : isIn e
        · rfl
        · exact absurd h hEin
      have heLen2 : e.length ≥ 2 := by
        have h1 : e.length ≥ 1 := (hElig e heD).1
        by_cases hlen1 : e.length = 1
        · exfalso
          cases heq : e with
          | nil => simp [heq] at hlen1
          | cons c rest =>
            cases rest with
            | nil =>
              have hc : c ∈ sOut := by
                rw [heq] at heAny
                simp only [List.any_cons, List.any_nil, Bool.or_false] at heAny
                exact List.contains_iff_mem.mp heAny
              exact hD_nosout c hc (heq ▸ heD)
            | cons _ _ => simp [heq] at hlen1
        · omega
      cases hout : outChild with
      | none =>
        rw [hout] at hOutChk
        dsimp only at hOutChk
        have heCov := mem_eOutCoversAt progs cap p b hp alpha K hK sOut fPerpAnnihs hfLen
          loc.pidx (loc.word progs) pos hpos maxShared hmax' i j hi hjp hj
          (hElig e heD) heLen2 heAny (hD_orth e heD)
        have hemp : eOutCoversAt progs cap p b alpha K sOut fPerpAnnihs (loc.word progs) pos maxShared = [] :=
          List.isEmpty_iff.mp hOutChk
        rw [hemp] at heCov
        exact nomatch heCov
      | some oc =>
        rw [hout] at hOutChk
        dsimp only at hOutChk
        have hlt_oc : sizeOf oc < sizeOf (PeelNode.peelBranch loc pos maxShared inChildren coverMaps outChild) := by
          subst hout
          simp only [PeelNode.peelBranch.sizeOf_spec, Option.some.sizeOf_spec]
          omega
        have hfOut' : ∀ pair ∈ ((loc, pos) :: fOut), ∃ a c, a ≤ pair.2 ∧ pair.2 < c ∧
            c ≤ (pair.1.word progs).length ∧ slice (pair.1.word progs) a c ∈ D ∧
            (slice (pair.1.word progs) a c).any (fun ch => sOut.contains ch) = true := by
          intro pair hp_mem
          rcases List.mem_cons.mp hp_mem with rfl | hp_old
          · exact ⟨i, j, hi, hjp, hj, heD, heAny⟩
          · exact hfOut pair hp_old
        exact verifyPeelNode_sound progs cap af p b refutes rIn hp hb alpha K hK sOut fPerpAnnihs hfLen
          alphaIn KIn hKIn D hElig hBlkParse hDlen hD_orth hD_nosout rankVecsIn rankDualsIn
          hrIn_len hrIn_dlen hrIn_span hrIn_diag hrIn_low hKIn_orth
          oc basisIn annihIn ((loc, pos) :: fOut) hinvIn hfOut' hOutChk
termination_by sizeOf node
decreasing_by
  all_goals
    simp_wf
    first
    | (simp only [PeelNode.peelBranch.sizeOf_spec] at _hlt_ch; exact _hlt_ch)
    | (simp only [PeelNode.peelBranch.sizeOf_spec] at hlt_oc; exact hlt_oc)

/-- Verify an outer `ProofNode` at current subspace `(basis, annih)`. -/
def verifyProofNode (sidx : Array (List (Nat × Word))) (progs : Corpus) (cap : Option Nat)
    (af : Option (List Nat)) (p b refutes r : Nat)
    (alpha : List Nat) (K : List (List Nat)) (basis annih : List (List Nat)) : ProofNode → Bool
  | ProofNode.rankLeaf =>
    decide (r + basis.length > refutes)
  | ProofNode.stuckLeaf loc reach maxShared annihLeaf =>
    let blk := loc.word progs
    let d := K.length
    decide (r + basis.length == refutes) &&
    checkBlockAllowed sidx progs af loc &&
    decide (reach.getD 0 false == true) &&
    decide (reach.getD blk.length false == false) &&
    checkMaxSharedReach sidx progs loc.pidx blk reach maxShared &&
    decide (annihLeaf.length == d) &&
    (basis.all fun brow => checkOrth p d annihLeaf brow) &&
    (let P := computePrefixPhi p b alpha K blk
     let pairs := eligibleCrossingPairs progs cap blk reach maxShared
     pairs.all fun (i, j) =>
       let diff := vecSubMod p (P.getD j []) (P.getD i [])
       checkNonOrth p d annihLeaf diff)
  | ProofNode.branchNode loc reach maxShared children coverMaps =>
    let blk := loc.word progs
    let d := K.length
    checkBlockAllowed sidx progs af loc &&
    decide (reach.getD 0 false == true) &&
    decide (reach.getD blk.length false == false) &&
    checkMaxSharedReach sidx progs loc.pidx blk reach maxShared &&
    (children.attach.all fun ⟨(nb, na, ch), hmem⟩ =>
      have : sizeOf ch < 1 + sizeOf loc + sizeOf reach + sizeOf maxShared + sizeOf children + sizeOf coverMaps := by
        have hlt := sizeOf_proofChild_lt (loc := loc) (reach := reach) (maxShared := maxShared) (children := children) (coverMaps := coverMaps) hmem
        simp only [ProofNode.branchNode.sizeOf_spec] at hlt
        exact hlt
      checkChildDual p d basis nb na &&
      verifyProofNode sidx progs cap af p b refutes r alpha K (basis ++ [nb]) (annih ++ [na]) ch) &&
    (let P := computePrefixPhi p b alpha K blk
     let pairs := eligibleCrossingPairs progs cap blk reach maxShared
     checkCoverPairs (fun (i, j) cm =>
       match children[cm.childIdx]? with
       | none => false
       | some (nb, _, _) =>
         let diff := vecSubMod p (P.getD j []) (P.getD i [])
         checkSpanStep p d basis nb diff cm.lam cm.coords) pairs coverMaps)
  | ProofNode.peelNode sOut sOutAnnihs fPerpAnnihs alphaIn rankBlocksIn rankDualsIn kernelIn peelRoot =>
    let d := K.length
    decide (r + basis.length == refutes) &&
    decide (sOut.length == sOutAnnihs.length) &&
    ((List.finRange sOut.length).all fun i =>
      let c := sOut.getD i.val 0
      let a := sOutAnnihs.getD i.val []
      decide (a.length == d) &&
      (basis.all fun brow => checkOrth p d a brow) &&
      checkNonOrth p d a (computePhi p b alpha K [c])) &&
    (fPerpAnnihs.all fun a =>
      decide (a.length == d) &&
      basis.all fun brow => checkOrth p d a brow) &&
    (rankBlocksIn.all fun loc =>
      checkBlockAllowed sidx progs af loc &&
      (loc.word progs).all (fun c => !sOut.contains c)) &&
    (let rVecsIn := rankBlocksIn.map (fun loc => computeWordVec p b alphaIn (loc.word progs))
     checkTriangular p alphaIn.length rVecsIn rankDualsIn &&
     (kernelIn.all fun krow =>
       decide (krow.length == alphaIn.length) &&
       rVecsIn.all fun bv => checkOrth p alphaIn.length krow bv) &&
     verifyPeelNode sidx progs cap af p b refutes rankBlocksIn.length alpha K sOut fPerpAnnihs
       alphaIn kernelIn [] [] [] peelRoot)
termination_by node => sizeOf node

/-- Soundness of `verifyProofNode` (generalized to any eligible dictionary `D` parsing all allowed forced blocks). -/
theorem verifyProofNode_sound (progs : Corpus) (cap : Option Nat) (af : Option (List Nat))
    (p b refutes : Nat) (hp : IsPrime p) (hb : b % p ≠ 0)
    (alpha : List Nat) (K : List (List Nat)) (hK : ∀ row ∈ K, row.length = alpha.length)
    (D : List Word)
    (hElig : ∀ e ∈ D, Eligible progs cap e)
    (hBlkParse : ∀ loc, checkBlockAllowed (buildSuffixIndex progs) progs af loc = true → Parses D (loc.word progs))
    (hDlen : D.length ≤ refutes)
    (rankVecs rankDuals : List (List Nat))
    (hrankLen : rankVecs.length = rankDuals.length)
    (hrankSpan : ∀ i : Fin rankVecs.length,
      InSpanF p (D.map (wordVec p b alpha)) (listVec (m := alpha.length) (rankVecs.getD i.val [])))
    (hrankDiag : ∀ i : Fin rankVecs.length,
      dotF p (listVec (m := alpha.length) (rankDuals.getD i.val []))
             (listVec (m := alpha.length) (rankVecs.getD i.val [])) % p ≠ 0)
    (hrankLow : ∀ (i j : Fin rankVecs.length), j.val < i.val →
      dotF p (listVec (m := alpha.length) (rankDuals.getD i.val []))
             (listVec (m := alpha.length) (rankVecs.getD j.val [])) % p = 0)
    (hKorth : ∀ (t : Fin K.length) (i : Fin rankVecs.length),
      dotF p (listVec (m := alpha.length) (K.get t))
             (listVec (m := alpha.length) (rankVecs.getD i.val [])) % p = 0)
    (node : ProofNode) (basis annih : List (List Nat))
    (hinv : NodeInv p b alpha K D basis annih)
    (hchk : verifyProofNode (buildSuffixIndex progs) progs cap af p b refutes rankVecs.length alpha K basis annih node = true) :
    False := by
  have hspare0_orth : rankVecs.length + basis.length = refutes →
      ∀ a : List Nat, a.length = K.length →
      (∀ t : Fin basis.length, dotF p (listVec (m := K.length) a) (listVec (m := K.length) (basis.getD t.val [])) % p = 0) →
      ∀ e ∈ D, dotF p (listVec (m := K.length) a) (projK p K (wordVec p b alpha e)) % p = 0 := by
    intro hsp0 a haLen haOrth e heD
    by_cases hz : dotF p (listVec (m := K.length) a) (projK p K (wordVec p b alpha e)) % p = 0
    · exact hz
    · exfalso
      let ePhi : List Nat := computePhi p b alpha K e
      have hePhiLen : ePhi.length = K.length := by simp [ePhi, computePhi]
      have hdiag_e : dotF p (listVec (m := K.length) a) (listVec (m := K.length) ePhi) % p ≠ 0 := by
        have hcong := dotF_cong (p := p) (listVec (m := K.length) a)
          (listVec (m := K.length) ePhi) (projK p K (wordVec p b alpha e))
          (fun c => listVec_computePhi p b alpha K e hK c)
        rw [hcong]; exact hz
      obtain ⟨hlen, hBlens, hBdiag, hBlow, uVecs, huSpan, huProj⟩ := hinv
      let uVecs' : Fin (basis ++ [ePhi]).length → Fin alpha.length → Nat := fun t =>
        if hlt : t.val < basis.length then uVecs ⟨t.val, hlt⟩ else wordVec p b alpha e
      have hinv' : NodeInv p b alpha K D (basis ++ [ePhi]) (annih ++ [a]) := by
        refine ⟨by simp [hlen], ?_, ?_, ?_, uVecs', ?_, ?_⟩
        · intro t
          have ht_bound : t.val < basis.length + 1 := by simpa using t.isLt
          by_cases hlt : t.val < basis.length
          · rw [getD_append_left _ _ _ _ hlt]; exact hBlens ⟨t.val, hlt⟩
          · have heq : t.val = basis.length := by omega
            rw [heq, getD_append_right _ _ _ _ (Nat.le_refl _), Nat.sub_self, List.getD_cons_zero]
            exact hePhiLen
        · intro t
          have ht_bound : t.val < basis.length + 1 := by simpa using t.isLt
          by_cases hlt : t.val < basis.length
          · rw [getD_append_left _ _ _ _ hlt, getD_append_left _ _ _ _ (by omega)]
            exact hBdiag ⟨t.val, hlt⟩
          · have heq : t.val = basis.length := by omega
            rw [heq, getD_append_right _ _ _ _ (Nat.le_refl _),
                getD_append_right _ _ _ _ (by omega)]
            simp only [hlen, Nat.sub_self, List.getD_cons_zero]
            exact hdiag_e
        · intro t u htu
          have ht_bound : t.val < basis.length + 1 := by simpa using t.isLt
          by_cases hlt : t.val < basis.length
          · have hu_lt : u.val < basis.length := by omega
            rw [getD_append_left _ _ _ _ (by omega), getD_append_left _ _ _ _ hu_lt]
            exact hBlow ⟨t.val, hlt⟩ ⟨u.val, hu_lt⟩ htu
          · have heq : t.val = basis.length := by omega
            have hu_lt : u.val < basis.length := by omega
            rw [heq, getD_append_right _ _ _ _ (by omega), getD_append_left _ _ _ _ hu_lt]
            simp only [hlen, Nat.sub_self, List.getD_cons_zero]
            exact haOrth ⟨u.val, hu_lt⟩
        · intro t
          dsimp only [uVecs']
          split
          · next hlt => exact huSpan ⟨t.val, hlt⟩
          · next _ => exact InSpanF_mem (List.mem_map.mpr ⟨e, heD, rfl⟩)
        · intro t c
          have ht_bound : t.val < basis.length + 1 := by simpa using t.isLt
          dsimp only [uVecs']
          split
          · next hlt => rw [getD_append_left _ _ _ _ hlt]; exact huProj ⟨t.val, hlt⟩ c
          · next _ =>
            have heq : t.val = basis.length := by omega
            rw [heq, getD_append_right _ _ _ _ (Nat.le_refl _), Nat.sub_self, List.getD_cons_zero]
            exact (listVec_computePhi p b alpha K e hK c).symm
      have hbound := combined_dim_bound p b hp alpha K D rankVecs rankDuals
        hrankLen hrankSpan hrankDiag hrankLow hKorth (basis ++ [ePhi]) (annih ++ [a]) hinv'
      simp only [List.length_append, List.length_singleton] at hbound
      omega
  match node with
  | ProofNode.rankLeaf =>
    unfold verifyProofNode at hchk
    simp only [decide_eq_true_eq] at hchk
    have hbound := combined_dim_bound p b hp alpha K D rankVecs rankDuals
      hrankLen hrankSpan hrankDiag hrankLow hKorth basis annih hinv
    omega
  | ProofNode.stuckLeaf loc reach maxShared annihLeaf =>
    unfold verifyProofNode at hchk
    simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq, List.all_eq_true] at hchk
    obtain ⟨⟨⟨⟨⟨⟨⟨hsp0, hblk⟩, hr0⟩, hrn⟩, hmax⟩, haLen⟩, haOrthB⟩, hPairs⟩ := hchk
    have hparse := hBlkParse loc hblk
    obtain ⟨i, j, hij, hj, hri, hrj, heD⟩ :=
      parses_crosses_cut D (loc.word progs) hparse (fun e he => (hElig e he).1)
        (fun k => reach.getD k false) hr0 hrn
    have hmaxR : ∀ k < (loc.word progs).length, reach.getD k false = true →
        checkMaxSharedAtIdx (buildSuffixIndex progs) progs loc.pidx (loc.word progs) k (maxShared.getD k 0) = true := by
      intro k hk hrk
      unfold checkMaxSharedReach at hmax
      dsimp only at hmax
      simp only [array_getD_toArray] at hmax
      rw [List.all_eq_true] at hmax
      have h1 := hmax k (List.mem_range.mpr hk)
      simp only [hrk, ↓reduceIte] at h1
      exact h1
    have hmemP := mem_eligibleCrossingPairs progs cap loc.pidx (loc.word progs) reach maxShared hmaxR
      i j hij hj hri hrj (hElig _ heD)
    have hnonorth := (checkNonOrth_sound p K.length annihLeaf _ (hPairs (i, j) hmemP)).2.2
    have haOrth : ∀ t : Fin basis.length,
        dotF p (listVec (m := K.length) annihLeaf) (listVec (m := K.length) (basis.getD t.val [])) % p = 0 := by
      intro t
      exact (checkOrth_sound p K.length annihLeaf _ (haOrthB _ (getD_mem_of_lt basis t.val [] t.isLt))).2.2
    have hzero := hspare0_orth hsp0 annihLeaf haLen haOrth (slice (loc.word progs) i j) heD
    apply hnonorth
    have hcong := dotF_cong (p := p) (listVec (m := K.length) annihLeaf)
      (listVec (m := K.length) (vecSubMod p ((computePrefixPhi p b alpha K (loc.word progs)).getD j [])
                                            ((computePrefixPhi p b alpha K (loc.word progs)).getD i [])))
      (fun t => (b ^ i * projK p K (wordVec p b alpha (slice (loc.word progs) i j)) t) % p)
      (fun t => by rw [vecSubMod_eq_scaled_phi p b hp alpha K hK (loc.word progs) i j (by omega) hj t, Nat.mod_mod])
    rw [hcong]
    unfold dotF
    have hscale : (List.finRange K.length).foldl
        (fun acc t => (acc + listVec (m := K.length) annihLeaf t *
          ((b ^ i * projK p K (wordVec p b alpha (slice (loc.word progs) i j)) t) % p)) % p) 0 =
        (List.finRange K.length).foldl
        (fun acc t => (acc + b ^ i * (listVec (m := K.length) annihLeaf t *
          projK p K (wordVec p b alpha (slice (loc.word progs) i j)) t)) % p) 0 := by
      apply foldl_mod_eq
      intro t _
      rw [Nat.mul_mod (listVec annihLeaf t), Nat.mod_mod, ← Nat.mul_mod]
      have : listVec (m := K.length) annihLeaf t * (b ^ i * projK p K (wordVec p b alpha (slice (loc.word progs) i j)) t) =
             b ^ i * (listVec (m := K.length) annihLeaf t * projK p K (wordVec p b alpha (slice (loc.word progs) i j)) t) := by
        rw [← Nat.mul_assoc, Nat.mul_comm (listVec annihLeaf t), Nat.mul_assoc]
      rw [this]
    unfold dotF at hzero
    rw [hscale, foldl_scale_mod, Nat.mul_mod, hzero, Nat.mul_zero, Nat.zero_mod]
  | ProofNode.branchNode loc reach maxShared children coverMaps =>
    unfold verifyProofNode at hchk
    simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq, List.all_eq_true] at hchk
    obtain ⟨⟨⟨⟨⟨hblk, hr0⟩, hrn⟩, hmax⟩, hChAll⟩, hPairs⟩ := hchk
    have hparse := hBlkParse loc hblk
    obtain ⟨i, j, hij, hj, hri, hrj, heD⟩ :=
      parses_crosses_cut D (loc.word progs) hparse (fun e he => (hElig e he).1)
        (fun k => reach.getD k false) hr0 hrn
    have hmaxR : ∀ k < (loc.word progs).length, reach.getD k false = true →
        checkMaxSharedAtIdx (buildSuffixIndex progs) progs loc.pidx (loc.word progs) k (maxShared.getD k 0) = true := by
      intro k hk hrk
      unfold checkMaxSharedReach at hmax
      dsimp only at hmax
      simp only [array_getD_toArray] at hmax
      rw [List.all_eq_true] at hmax
      have h1 := hmax k (List.mem_range.mpr hk)
      simp only [hrk, ↓reduceIte] at h1
      exact h1
    have hmemP := mem_eligibleCrossingPairs progs cap loc.pidx (loc.word progs) reach maxShared hmaxR
      i j hij hj hri hrj (hElig _ heD)
    obtain ⟨cm, hmap⟩ := checkCoverPairs_mem hPairs hmemP
    dsimp only at hmap
    cases hch : children[cm.childIdx]? with
    | none => rw [hch] at hmap; exact Bool.noConfusion hmap
    | some triple =>
      obtain ⟨nb, na, ch⟩ := triple
      rw [hch] at hmap
      dsimp only at hmap
      have hch_mem : (nb, na, ch) ∈ children := List.mem_of_getElem? hch
      have hch_ok := hChAll ⟨(nb, na, ch), hch_mem⟩ (List.mem_attach _ _)
      obtain ⟨hdual, hrec⟩ := hch_ok
      unfold checkChildDual at hdual
      simp only [Bool.and_eq_true, List.all_eq_true] at hdual
      have hno := checkNonOrth_sound p K.length na nb hdual.1
      have horth : ∀ t : Fin basis.length,
          dotF p (listVec (m := K.length) na) (listVec (m := K.length) (basis.getD t.val [])) % p = 0 := by
        intro t
        exact (checkOrth_sound p K.length na _ (hdual.2 _ (getD_mem_of_lt basis t.val [] t.isLt))).2.2
      have hinv' := nodeInv_extend hp hb alpha K hK D basis annih hinv
        nb na hno.2.1 hno.2.2 horth (slice (loc.word progs) i j) heD i
        (vecSubMod p ((computePrefixPhi p b alpha K (loc.word progs)).getD j [])
                     ((computePrefixPhi p b alpha K (loc.word progs)).getD i []))
        (fun c => vecSubMod_eq_scaled_phi p b hp alpha K hK (loc.word progs) i j (by omega) hj c)
        cm.lam cm.coords hmap
      have _hlt_ch : sizeOf ch < sizeOf (ProofNode.branchNode loc reach maxShared children coverMaps) :=
        sizeOf_proofChild_lt hch_mem
      exact verifyProofNode_sound progs cap af p b refutes hp hb alpha K hK D hElig hBlkParse hDlen
        rankVecs rankDuals hrankLen hrankSpan hrankDiag hrankLow hKorth
        ch (basis ++ [nb]) (annih ++ [na]) hinv' hrec
  | ProofNode.peelNode sOut sOutAnnihs fPerpAnnihs alphaIn rankBlocksIn rankDualsIn kernelIn peelRoot =>
    unfold verifyProofNode at hchk
    simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq, List.all_eq_true] at hchk
    obtain ⟨⟨⟨⟨⟨hsp0, _⟩, hsAnn⟩, hfAnn⟩, hBlkIn⟩, ⟨⟨hTriIn, hKInChk⟩, hPeel⟩⟩ := hchk
    have hD_orth : ∀ e ∈ D, ∀ a ∈ fPerpAnnihs,
        dotF p (listVec (m := K.length) a) (projK p K (wordVec p b alpha e)) % p = 0 := by
      intro e heD a ha
      have haOk := hfAnn a ha
      have haOrth : ∀ t : Fin basis.length,
          dotF p (listVec (m := K.length) a) (listVec (m := K.length) (basis.getD t.val [])) % p = 0 := by
        intro t
        exact (checkOrth_sound p K.length a _ (haOk.2 _ (getD_mem_of_lt basis t.val [] t.isLt))).2.2
      exact hspare0_orth hsp0 a haOk.1 haOrth e heD
    have hD_nosout : ∀ c ∈ sOut, [c] ∉ D := by
      intro c hc hcD
      obtain ⟨idx, hidx, hget⟩ := List.mem_iff_getElem.mp hc
      have hci := hsAnn ⟨idx, hidx⟩ (List.mem_finRange _)
      obtain ⟨⟨haLen, haOrthB⟩, hnon⟩ := hci
      have hgetD : sOut.getD idx 0 = c := by
        rw [getD_eq_getElem _ _ _ hidx]; exact hget
      rw [hgetD] at hnon
      have haOrth : ∀ t : Fin basis.length,
          dotF p (listVec (m := K.length) (sOutAnnihs.getD idx [])) (listVec (m := K.length) (basis.getD t.val [])) % p = 0 := by
        intro t
        exact (checkOrth_sound p K.length _ _ (haOrthB _ (getD_mem_of_lt basis t.val [] t.isLt))).2.2
      have hz := hspare0_orth hsp0 (sOutAnnihs.getD idx []) haLen haOrth [c] hcD
      have hne := (checkNonOrth_sound p K.length _ _ hnon).2.2
      have hcong := dotF_cong (p := p) (listVec (m := K.length) (sOutAnnihs.getD idx []))
        (listVec (m := K.length) (computePhi p b alpha K [c]))
        (projK p K (wordVec p b alpha [c]))
        (fun t => listVec_computePhi p b alpha K [c] hK t)
      rw [hcong] at hne
      exact hne hz
    let rVecsIn := rankBlocksIn.map (fun loc => computeWordVec p b alphaIn (loc.word progs))
    obtain ⟨hrIn_dlen, hrIn_diag, hrIn_low⟩ := checkTriangular_sound p alphaIn.length rVecsIn rankDualsIn hTriIn
    have hKIn_len : ∀ row ∈ kernelIn, row.length = alphaIn.length :=
      fun row hr => (hKInChk row hr).1
    have hKIn_orth : ∀ (t : Fin kernelIn.length) (i : Fin rVecsIn.length),
        dotF p (listVec (m := alphaIn.length) (kernelIn.get t))
               (listVec (m := alphaIn.length) (rVecsIn.getD i.val [])) % p = 0 := by
      intro t i
      have hk_mem : kernelIn.get t ∈ kernelIn := List.get_mem kernelIn t
      exact (checkOrth_sound p alphaIn.length _ _ ((hKInChk _ hk_mem).2 _ (getD_mem_of_lt rVecsIn i.val [] i.isLt))).2.2
    have hrIn_span : ∀ i : Fin rVecsIn.length,
        InSpanF p ((D.filter (fun e => e.all (fun c => !sOut.contains c))).map (wordVec p b alphaIn))
          (listVec (m := alphaIn.length) (rVecsIn.getD i.val [])) := by
      intro i
      have hi_lt : i.val < rankBlocksIn.length := by simpa [rVecsIn] using i.isLt
      let loc := rankBlocksIn[i.val]'hi_lt
      have hloc_ok := hBlkIn loc (List.getElem_mem hi_lt)
      have hparse := hBlkParse loc hloc_ok.1
      obtain ⟨pieces, hpmem, hpflat⟩ := hparse
      have hparse_in : Parses (D.filter (fun e => e.all (fun c => !sOut.contains c))) (loc.word progs) := by
        refine ⟨pieces, ?_, hpflat⟩
        intro x hx
        rw [List.mem_filter]
        refine ⟨hpmem x hx, ?_⟩
        rw [List.all_eq_true]
        intro ch hch
        have hch_blk : ch ∈ loc.word progs := by
          rw [← hpflat, List.mem_flatten]
          exact ⟨x, hx, hch⟩
        exact hloc_ok.2 ch hch_blk
      have hsp := parses_inSpan p b alphaIn (D.filter (fun e => e.all (fun c => !sOut.contains c))) (loc.word progs) hparse_in
      refine InSpanF.cong _ _ ?_ hsp
      intro j
      have hget : rVecsIn.getD i.val [] = computeWordVec p b alphaIn (loc.word progs) := by
        rw [getD_eq_getElem _ _ _ i.isLt]
        simp [rVecsIn, loc]
      rw [hget, listVec_computeWordVec]
    have hinvIn0 : NodeInv p b alphaIn kernelIn (D.filter (fun e => e.all (fun c => !sOut.contains c))) [] [] :=
      ⟨rfl, fun t => Fin.elim0 t, fun t => Fin.elim0 t, fun t _ => Fin.elim0 t,
       ⟨fun t => Fin.elim0 t, fun t => Fin.elim0 t, fun t _ => Fin.elim0 t⟩⟩
    exact verifyPeelNode_sound progs cap af p b refutes rankBlocksIn.length hp hb alpha K hK
      sOut fPerpAnnihs (fun a ha => (hfAnn a ha).1) alphaIn kernelIn hKIn_len
      D hElig hBlkParse hDlen hD_orth hD_nosout rVecsIn rankDualsIn
      (by simp [rVecsIn]) hrIn_dlen hrIn_span hrIn_diag hrIn_low hKIn_orth
      peelRoot [] [] [] hinvIn0 (fun _ h => nomatch h) hPeel
termination_by sizeOf node
decreasing_by
  simp_wf
  simp only [ProofNode.branchNode.sizeOf_spec] at _hlt_ch
  exact _hlt_ch

-- ============================================================================
-- Top-Level Certified Checker and Master Soundness Theorem
-- ============================================================================

/-- Filtered certificate checker (reused by both single certs and disjoint-alphabet splits). -/
def verifyCertWithFilter (sidx : Array (List (Nat × Word))) (progs : Corpus)
    (cap : Option Nat) (af : Option (List Nat)) (cert : WitnessCert) : Bool :=
  checkPrime cert.p &&
  decide (cert.b % cert.p != 0) &&
  (cert.rankBlocks.all fun loc => checkBlockAllowed sidx progs af loc) &&
  (let rVecs := cert.rankBlocks.map (fun loc => computeWordVec cert.p cert.b cert.alpha (loc.word progs))
   checkTriangular cert.p cert.alpha.length rVecs cert.rankDuals &&
   (cert.kernel.all fun krow =>
     decide (krow.length == cert.alpha.length) &&
     rVecs.all fun bv => checkOrth cert.p cert.alpha.length krow bv) &&
   verifyProofNode sidx progs cap af cert.p cert.b cert.refutes cert.rankBlocks.length
     cert.alpha cert.kernel [] [] cert.root)

theorem verifyCertWithFilter_sound (progs : Corpus) (cap : Option Nat) (af : Option (List Nat))
    (cert : WitnessCert) (D : List Word)
    (hElig : ∀ e ∈ D, Eligible progs cap e)
    (hBlkParse : ∀ loc, checkBlockAllowed (buildSuffixIndex progs) progs af loc = true → Parses D (loc.word progs))
    (hDlen : D.length ≤ cert.refutes)
    (h : verifyCertWithFilter (buildSuffixIndex progs) progs cap af cert = true) :
    False := by
  unfold verifyCertWithFilter at h
  simp only [Bool.and_eq_true] at h
  obtain ⟨⟨⟨hprime, hb_dec⟩, hBlks_all⟩, ⟨⟨hTri, hKer_all⟩, hRoot⟩⟩ := h
  have hb : cert.b % cert.p ≠ 0 := by simpa using hb_dec
  have hBlks : ∀ loc ∈ cert.rankBlocks, checkBlockAllowed (buildSuffixIndex progs) progs af loc = true :=
    List.all_eq_true.mp hBlks_all
  have hKer : ∀ krow ∈ cert.kernel, krow.length = cert.alpha.length ∧
      ∀ bv ∈ (cert.rankBlocks.map (fun loc => computeWordVec cert.p cert.b cert.alpha (loc.word progs))),
        checkOrth cert.p cert.alpha.length krow bv = true := by
    intro krow hk
    have hk' := List.all_eq_true.mp hKer_all krow hk
    simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq, List.all_eq_true] at hk'
    exact hk'
  have hp : IsPrime cert.p := checkPrime_sound cert.p hprime
  let rVecs := cert.rankBlocks.map (fun loc => computeWordVec cert.p cert.b cert.alpha (loc.word progs))
  obtain ⟨hrLen, hrDiag, hrLow⟩ := checkTriangular_sound cert.p cert.alpha.length rVecs cert.rankDuals hTri
  have hKlen : ∀ row ∈ cert.kernel, row.length = cert.alpha.length := fun row hr => (hKer row hr).1
  have hKorth : ∀ (t : Fin cert.kernel.length) (i : Fin rVecs.length),
      dotF cert.p (listVec (m := cert.alpha.length) (cert.kernel.get t))
                  (listVec (m := cert.alpha.length) (rVecs.getD i.val [])) % cert.p = 0 := by
    intro t i
    have hk_mem : cert.kernel.get t ∈ cert.kernel := List.get_mem cert.kernel t
    exact (checkOrth_sound cert.p cert.alpha.length _ _ ((hKer _ hk_mem).2 _ (getD_mem_of_lt rVecs i.val [] i.isLt))).2.2
  have hrSpan : ∀ i : Fin rVecs.length,
      InSpanF cert.p (D.map (wordVec cert.p cert.b cert.alpha))
        (listVec (m := cert.alpha.length) (rVecs.getD i.val [])) := by
    intro i
    have hi_lt : i.val < cert.rankBlocks.length := by simpa [rVecs] using i.isLt
    let loc := cert.rankBlocks[i.val]'hi_lt
    have hparse := hBlkParse loc (hBlks loc (List.getElem_mem hi_lt))
    have hsp := parses_inSpan cert.p cert.b cert.alpha D (loc.word progs) hparse
    refine InSpanF.cong _ _ ?_ hsp
    intro j
    have hget : rVecs.getD i.val [] = computeWordVec cert.p cert.b cert.alpha (loc.word progs) := by
      rw [getD_eq_getElem _ _ _ i.isLt]; simp [rVecs, loc]
    rw [hget, listVec_computeWordVec]
  have hinv0 : NodeInv cert.p cert.b cert.alpha cert.kernel D [] [] :=
    ⟨rfl, fun t => Fin.elim0 t, fun t => Fin.elim0 t, fun t _ => Fin.elim0 t,
     ⟨fun t => Fin.elim0 t, fun t => Fin.elim0 t, fun t _ => Fin.elim0 t⟩⟩
  have hrlen_eq : rVecs.length = cert.rankBlocks.length := by simp [rVecs]
  rw [← hrlen_eq] at hRoot
  exact verifyProofNode_sound progs cap af cert.p cert.b cert.refutes hp hb
    cert.alpha cert.kernel hKlen D hElig hBlkParse hDlen
    rVecs cert.rankDuals hrLen hrSpan hrDiag hrLow hKorth
    cert.root [] [] hinv0 hRoot

/-- Top-level formally verified Boolean certificate checker (single certificate). -/
def verifyCert (progs : Corpus) (cap : Option Nat) (cert : WitnessCert) : Bool :=
  verifyCertWithFilter (buildSuffixIndex progs) progs cap none cert

/-- **MASTER SOUNDNESS THEOREM (Single Cert)** (Zero `sorry`, pure Lean 4 core). -/
theorem verifyCert_sound (progs : Corpus) (cap : Option Nat) (cert : WitnessCert)
    (h : verifyCert progs cap cert = true) :
    ¬ ∃ D : List Word, ValidDict progs cap D ∧ D.length ≤ cert.refutes := by
  intro ⟨D, hvalid, hDlen⟩
  exact verifyCertWithFilter_sound progs cap none cert D hvalid.1
    (fun loc hchk => by
      unfold checkBlockAllowed at hchk
      simp only [Bool.and_true] at hchk
      exact checkForcedBlockIdx_parses progs cap D hvalid loc hchk)
    hDlen h

-- ============================================================================
-- Disjoint-Alphabet Component Decomposition (`TopCert.split`)
-- ============================================================================

/-- Top-level certificate: either a single `WitnessCert` (`SBW1`) or a disjoint-alphabet
    component decomposition (`SBW2`) summing component lower bounds. -/
inductive TopCert where
  | single (cert : WitnessCert)
  | split (refutes : Nat) (comps : List (List Nat × WitnessCert))

def TopCert.refutes : TopCert → Nat
  | single c => c.refutes
  | split r _ => r

def TopCert.rankCount : TopCert → Nat
  | single c => c.rankBlocks.length
  | split _ cs => cs.foldl (fun acc p => acc + p.2.rankBlocks.length) 0

def checkPairwiseDisjointAlphas (alphas : List (List Nat)) : Bool :=
  (List.finRange alphas.length).all fun i =>
    (List.finRange i.val).all fun j =>
      (alphas.getD i.val []).all fun c => !(alphas.getD j.val []).contains c

theorem checkPairwiseDisjointAlphas_sound (alphas : List (List Nat))
    (h : checkPairwiseDisjointAlphas alphas = true) (i j : Fin alphas.length) (hne : i ≠ j)
    (c : Nat) (hi : c ∈ alphas.getD i.val []) (hj : c ∈ alphas.getD j.val []) : False := by
  unfold checkPairwiseDisjointAlphas at h
  simp only [List.all_eq_true, Bool.not_eq_true'] at h
  have hlt_or : j.val < i.val ∨ i.val < j.val := by
    have : i.val ≠ j.val := fun eq => hne (Fin.ext eq)
    omega
  rcases hlt_or with hlt | hlt
  · have h1 := h i (List.mem_finRange i) ⟨j.val, hlt⟩ (List.mem_finRange _) c hi
    have h2 : (alphas.getD j.val []).contains c = true := List.contains_iff_mem.mpr hj
    rw [h2] at h1; exact Bool.noConfusion h1
  · have h1 := h j (List.mem_finRange j) ⟨i.val, hlt⟩ (List.mem_finRange _) c hj
    have h2 : (alphas.getD i.val []).contains c = true := List.contains_iff_mem.mpr hi
    rw [h2] at h1; exact Bool.noConfusion h1

/-- Indicator: word `e` uses exclusively characters from sub-alphabet `af`. -/
def inSubAlpha (af : List Nat) (e : Word) : Bool :=
  e.all (fun c => af.contains c)

/-- Disjoint-filter counting: if `alphas` are pairwise disjoint and every word in `D` is non-empty,
    then the sum of `|(D.filter (inSubAlpha af))|` across `af ∈ alphas` is `≤ |D|`. -/
theorem sum_filter_disjoint_le (D : List Word) (hnonempty : ∀ e ∈ D, e.length ≥ 1)
    (alphas : List (List Nat))
    (hdisj : ∀ i j : Fin alphas.length, i ≠ j →
      ∀ c, c ∈ alphas.getD i.val [] → c ∈ alphas.getD j.val [] → False) :
    alphas.foldl (fun acc af => acc + (D.filter (inSubAlpha af)).length) 0 ≤ D.length := by
  induction D with
  | nil =>
    have hz : ∀ (L : List (List Nat)), L.foldl (fun acc af => acc + ([].filter (inSubAlpha af)).length) 0 = 0 := by
      intro L
      induction L with
      | nil => rfl
      | cons _ t iht => simpa using iht
    rw [hz]; exact Nat.le_refl 0
  | cons e rest ih =>
    have he1 : e.length ≥ 1 := hnonempty e (List.mem_cons_self ..)
    have hrest : ∀ x ∈ rest, x.length ≥ 1 := fun x hx => hnonempty x (List.mem_cons_of_mem e hx)
    have hih := ih hrest
    have hstep : ∀ (L : List (List Nat)),
        (∀ i j : Fin L.length, i ≠ j → ∀ c, c ∈ L.getD i.val [] → c ∈ L.getD j.val [] → False) →
        L.foldl (fun acc af => acc + ((e :: rest).filter (inSubAlpha af)).length) 0 ≤
        L.foldl (fun acc af => acc + (rest.filter (inSubAlpha af)).length) 0 + 1 := by
      intro L hL
      have hcount : ∀ (M : List (List Nat)) (init1 init2 : Nat),
          (∀ i j : Fin M.length, i ≠ j → ∀ c, c ∈ M.getD i.val [] → c ∈ M.getD j.val [] → False) →
          (∀ af ∈ M, inSubAlpha af e = false) ∨
          (∃ k : Fin M.length, inSubAlpha (M.getD k.val []) e = true ∧
            ∀ j : Fin M.length, j ≠ k → inSubAlpha (M.getD j.val []) e = false) := by
        intro M _ _ hM
        by_cases hex : ∃ k : Fin M.length, inSubAlpha (M.getD k.val []) e = true
        · right
          obtain ⟨k, hk⟩ := hex
          refine ⟨k, hk, fun j hne => ?_⟩
          cases hj : inSubAlpha (M.getD j.val []) e
          · rfl
          · exfalso
            cases heq : e with
            | nil => simp [heq] at he1
            | cons c0 _ =>
              unfold inSubAlpha at hk hj
              rw [heq] at hk hj
              simp only [List.all_cons, Bool.and_eq_true] at hk hj
              exact hM k j (Ne.symm hne) c0
                (List.contains_iff_mem.mp hk.1) (List.contains_iff_mem.mp hj.1)
        · left
          intro af haf
          obtain ⟨idx, hidx, hget⟩ := List.mem_iff_getElem.mp haf
          cases hv : inSubAlpha af e
          · rfl
          · exfalso
            apply hex
            refine ⟨⟨idx, hidx⟩, ?_⟩
            rw [getD_eq_getElem M idx [] hidx, hget]; exact hv
      have hdiff : ∀ (M : List (List Nat)),
          M.foldl (fun acc af => acc + ((e :: rest).filter (inSubAlpha af)).length) 0 =
          M.foldl (fun acc af => acc + (rest.filter (inSubAlpha af)).length) 0 +
          M.foldl (fun acc af => acc + if inSubAlpha af e then 1 else 0) 0 := by
        intro M
        induction M with
        | nil => simp
        | cons af t ihm =>
          simp only [List.foldl_cons, Nat.zero_add]
          rw [foldl_add_init t (fun x => ((e :: rest).filter (inSubAlpha x)).length) _,
              foldl_add_init t (fun x => (rest.filter (inSubAlpha x)).length) _,
              foldl_add_init t (fun x => if inSubAlpha x e then 1 else 0) _, ihm]
          rw [List.filter_cons]
          cases ht : inSubAlpha af e <;> simp <;> omega
      rw [hdiff L]
      suffices hle1 : L.foldl (fun acc af => acc + if inSubAlpha af e then 1 else 0) 0 ≤ 1 by omega
      have hdisj_sum : ∀ (M : List (List Nat)),
          (∀ i j : Fin M.length, i ≠ j → ∀ c, c ∈ M.getD i.val [] → c ∈ M.getD j.val [] → False) →
          M.foldl (fun acc af => acc + if inSubAlpha af e then 1 else 0) 0 ≤ 1 := by
        intro M hM
        induction M with
        | nil => simp
        | cons af t iht =>
          simp only [List.foldl_cons, Nat.zero_add]
          have hM_tail : ∀ i j : Fin t.length, i ≠ j →
              ∀ c, c ∈ t.getD i.val [] → c ∈ t.getD j.val [] → False := by
            intro i j hne c hi hj
            exact hM ⟨i.val + 1, by simp⟩ ⟨j.val + 1, by simp⟩
              (fun h => hne (Fin.ext (by simpa using congrArg Fin.val h))) c
              (by simpa using hi) (by simpa using hj)
          cases ht : inSubAlpha af e with
          | false =>
            simp only [Bool.false_eq_true, ↓reduceIte]
            exact iht hM_tail
          | true =>
            simp only [↓reduceIte]
            rw [foldl_add_init t (fun x => if inSubAlpha x e then 1 else 0) 1]
            have hzero : ∀ x ∈ t, inSubAlpha x e = false := by
              intro x hx
              obtain ⟨idx, hidx, hget⟩ := List.mem_iff_getElem.mp hx
              cases hv : inSubAlpha x e
              · rfl
              · exfalso
                cases heq : e with
                | nil => simp [heq] at he1
                | cons c0 _ =>
                  unfold inSubAlpha at ht hv
                  rw [heq] at ht hv
                  simp only [List.all_cons, Bool.and_eq_true] at ht hv
                  have h0 : c0 ∈ (af :: t).getD 0 [] := List.contains_iff_mem.mp ht.1
                  have h1 : c0 ∈ (af :: t).getD (idx + 1) [] := by
                    simp only [List.getD_cons_succ, getD_eq_getElem t idx [] hidx, hget]
                    exact List.contains_iff_mem.mp hv.1
                  exact hM ⟨0, by simp⟩ ⟨idx + 1, by simp; omega⟩ (by intro h; simp at h) c0 h0 h1
            have hsum0 : ∀ (N : List (List Nat)), (∀ x ∈ N, inSubAlpha x e = false) →
                N.foldl (fun acc x => acc + if inSubAlpha x e then 1 else 0) 0 = 0 := by
              intro N hN
              induction N with
              | nil => rfl
              | cons a s ihs =>
                simp only [List.foldl_cons, hN a (List.mem_cons_self ..), Bool.false_eq_true, ↓reduceIte, Nat.add_zero]
                exact ihs (fun x hx => hN x (List.mem_cons_of_mem a hx))
            rw [hsum0 t hzero]; omega
      exact hdisj_sum L hL
    have hs := hstep alphas hdisj
    simp only [List.length_cons]
    omega

/-- Top-level certified checker for both single (`SBW1`) and component-split (`SBW2`) certificates. -/
def verifyTopCert (progs : Corpus) (cap : Option Nat) : TopCert → Bool
  | TopCert.single cert => verifyCert progs cap cert
  | TopCert.split refutes comps =>
    let sidx := buildSuffixIndex progs
    checkPairwiseDisjointAlphas (comps.map Prod.fst) &&
    (comps.all fun p => verifyCertWithFilter sidx progs cap (some p.1) p.2) &&
    decide (comps.foldl (fun acc p => acc + (p.2.refutes + 1)) 0 > refutes)

/-- **MASTER SOUNDNESS THEOREM (Full `TopCert` including Disjoint-Alphabet Component Splits)**:
    Zero `sorry`, pure Lean 4 core. -/
theorem verifyTopCert_sound (progs : Corpus) (cap : Option Nat) (tc : TopCert)
    (h : verifyTopCert progs cap tc = true) :
    ¬ ∃ D : List Word, ValidDict progs cap D ∧ D.length ≤ tc.refutes := by
  cases tc with
  | single cert =>
    exact verifyCert_sound progs cap cert h
  | split refutes comps =>
    intro ⟨D, hvalid, hDlen⟩
    unfold verifyTopCert at h
    dsimp only at h
    simp only [Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at h
    obtain ⟨⟨hdisj, hcomps⟩, hsum_gt⟩ := h
    have hcomp_lb : ∀ p ∈ comps, p.2.refutes + 1 ≤ (D.filter (inSubAlpha p.1)).length := by
      intro ⟨af, cert⟩ hp
      by_cases hle : (D.filter (inSubAlpha af)).length ≤ cert.refutes
      · exfalso
        have hElig_sub : ∀ e ∈ D.filter (inSubAlpha af), Eligible progs cap e := by
          intro e he; exact hvalid.1 e (List.mem_filter.mp he).1
        have hBlk_sub : ∀ loc, checkBlockAllowed (buildSuffixIndex progs) progs (some af) loc = true →
            Parses (D.filter (inSubAlpha af)) (loc.word progs) := by
          intro loc hblk
          unfold checkBlockAllowed at hblk
          simp only [Bool.and_eq_true, List.all_eq_true] at hblk
          obtain ⟨pieces, hpmem, hpflat⟩ := checkForcedBlockIdx_parses progs cap D hvalid loc hblk.1
          refine ⟨pieces, ?_, hpflat⟩
          intro x hx
          rw [List.mem_filter]
          refine ⟨hpmem x hx, ?_⟩
          unfold inSubAlpha
          rw [List.all_eq_true]
          intro ch hch
          have hch_blk : ch ∈ loc.word progs := by
            rw [← hpflat, List.mem_flatten]; exact ⟨x, hx, hch⟩
          exact hblk.2 ch hch_blk
        exact verifyCertWithFilter_sound progs cap (some af) cert (D.filter (inSubAlpha af))
          hElig_sub hBlk_sub hle (hcomps (af, cert) hp)
      · dsimp only; omega
    have hsum_le : comps.foldl (fun acc p => acc + (p.2.refutes + 1)) 0 ≤
        (comps.map Prod.fst).foldl (fun acc af => acc + (D.filter (inSubAlpha af)).length) 0 := by
      rw [List.foldl_map]
      suffices ∀ (L : List (List Nat × WitnessCert)) (a b : Nat), a ≤ b →
          (∀ p ∈ L, p.2.refutes + 1 ≤ (D.filter (inSubAlpha p.1)).length) →
          L.foldl (fun acc p => acc + (p.2.refutes + 1)) a ≤
          L.foldl (fun acc p => acc + (D.filter (inSubAlpha p.1)).length) b from
        this comps 0 0 (Nat.le_refl 0) hcomp_lb
      intro L
      induction L with
      | nil => intro a b hab _; exact hab
      | cons p t ih =>
        intro a b hab hlb
        simp only [List.foldl_cons]
        have hp1 := hlb p (List.mem_cons_self ..)
        exact ih (a + (p.2.refutes + 1)) (b + (D.filter (inSubAlpha p.1)).length) (by omega)
          (fun q hq => hlb q (List.mem_cons_of_mem p hq))
    have hdisj_le := sum_filter_disjoint_le D (fun e he => (hvalid.1 e he).1)
      (comps.map Prod.fst) (checkPairwiseDisjointAlphas_sound _ hdisj)
    simp only [TopCert.refutes] at hDlen
    omega

#print axioms verifyCert_sound
#print axioms verifyTopCert_sound

end SixBitLean
