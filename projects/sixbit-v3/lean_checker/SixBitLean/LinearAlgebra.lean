/-
  SixBitLean.LinearAlgebra — Finite-field linear algebra and Steinitz lower bound over F_p.

  Core theorem (`triangular_dual_card_le`):
  If `w_0, ..., w_{k-1} : Fin m → Nat` all lie in `InSpanF p D` and admit
  functionals `h_0, ..., h_{k-1} : Fin m → Nat` with
    (1) `dotF p (h i) (w i) % p ≠ 0`, and
    (2) `∀ j < i, dotF p (h i) (w j) % p = 0`,
  then `k ≤ D.length`.

  Zero external dependencies. Zero `sorry`.
-/
import SixBitLean.Field

namespace SixBitLean

/-- Dot product over `Fin m → Nat` modulo `p`. -/
def dotF (p : Nat) {m : Nat} (a b : Fin m → Nat) : Nat :=
  (List.finRange m).foldl (fun acc j => (acc + a j * b j) % p) 0

/-- Inductive definition of F_p-span of a list of vectors `S : List (Fin m → Nat)`. -/
inductive InSpanF (p : Nat) {m : Nat} (S : List (Fin m → Nat)) : (Fin m → Nat) → Prop where
  | zero : InSpanF p S (fun _ => 0)
  | add_smul (c : Nat) (u : Fin m → Nat) (hu : u ∈ S) (w : Fin m → Nat)
      (hw : InSpanF p S w) : InSpanF p S (fun j => (c * u j + w j) % p)
  | cong (u v : Fin m → Nat) (h : ∀ j, u j % p = v j % p)
      (hu : InSpanF p S u) : InSpanF p S v

theorem InSpanF_mem {p m : Nat} {S : List (Fin m → Nat)} {u : Fin m → Nat}
    (hu : u ∈ S) : InSpanF p S u := by
  have h1 : InSpanF p S (fun j => (1 * u j + 0) % p) :=
    InSpanF.add_smul 1 u hu (fun _ => 0) InSpanF.zero
  refine InSpanF.cong _ u ?_ h1
  intro j
  simp

theorem InSpanF_mono {p m : Nat} {S T : List (Fin m → Nat)}
    (hsub : ∀ x, x ∈ S → x ∈ T) {v : Fin m → Nat} (hv : InSpanF p S v) :
    InSpanF p T v := by
  induction hv with
  | zero => exact InSpanF.zero
  | add_smul c u hu w _ ih => exact InSpanF.add_smul c u (hsub u hu) w ih
  | cong u v heq _ ih => exact InSpanF.cong u v heq ih

theorem InSpanF_add {p m : Nat} {S : List (Fin m → Nat)} {u v : Fin m → Nat}
    (hu : InSpanF p S u) (hv : InSpanF p S v) :
    InSpanF p S (fun j => (u j + v j) % p) := by
  induction hu with
  | zero =>
    refine InSpanF.cong v _ ?_ hv
    intro j; simp
  | add_smul c x hx w _ ih =>
    have h1 := InSpanF.add_smul c x hx (fun j => (w j + v j) % p) ih
    refine InSpanF.cong _ _ ?_ h1
    intro j
    simp only [Nat.add_mod_mod, Nat.mod_add_mod, Nat.mod_mod, Nat.add_assoc]
  | cong a b heq _ ih =>
    refine InSpanF.cong _ _ ?_ ih
    intro j
    rw [Nat.add_mod, heq j, ← Nat.add_mod]

theorem InSpanF_smul {p m : Nat} {S : List (Fin m → Nat)} (c : Nat) {u : Fin m → Nat}
    (hu : InSpanF p S u) :
    InSpanF p S (fun j => (c * u j) % p) := by
  induction hu with
  | zero =>
    refine InSpanF.cong (fun _ => 0) _ ?_ InSpanF.zero
    intro j; simp
  | add_smul d x hx w _ ih =>
    have h1 := InSpanF.add_smul (c * d) x hx (fun j => (c * w j) % p) ih
    refine InSpanF.cong _ _ ?_ h1
    intro j
    simp only [Nat.mul_mod_mod, Nat.add_mod_mod, Nat.mod_mod, Nat.mul_add, Nat.mul_assoc]
  | cong a b heq _ ih =>
    refine InSpanF.cong _ _ ?_ ih
    intro j
    rw [Nat.mul_mod, heq j, ← Nat.mul_mod]

theorem InSpanF_trans {p m : Nat} {S T : List (Fin m → Nat)}
    (hST : ∀ x, x ∈ S → InSpanF p T x) {v : Fin m → Nat} (hv : InSpanF p S v) :
    InSpanF p T v := by
  induction hv with
  | zero => exact InSpanF.zero
  | add_smul c x hx w _ ih =>
    have hx' := InSpanF_smul c (hST x hx)
    have hsum := InSpanF_add hx' ih
    refine InSpanF.cong _ _ ?_ hsum
    intro j
    simp only [Nat.mod_add_mod, Nat.mod_mod]
  | cong a b heq _ ih => exact InSpanF.cong a b heq ih

/-- Helper: `foldl (fun acc j => (acc + f j) % p)` distributes over addition mod `p`. -/
theorem foldl_add_mod {α : Type} (p : Nat) (L : List α) (f : α → Nat) (init : Nat) :
    L.foldl (fun acc j => (acc + f j) % p) init % p =
    (init + L.foldl (fun acc j => (acc + f j) % p) 0) % p := by
  induction L generalizing init with
  | nil => simp
  | cons a t ih =>
    simp only [List.foldl_cons, Nat.zero_add]
    rw [ih ((init + f a) % p)]
    rw [Nat.add_mod init (List.foldl (fun acc j => (acc + f j) % p) (f a % p) t)]
    rw [ih (f a % p)]
    simp only [Nat.mod_add_mod, Nat.add_mod_mod, Nat.add_assoc]

theorem foldl_mod_eq {α : Type} (p : Nat) (L : List α) (f g : α → Nat) (init : Nat)
    (h : ∀ j ∈ L, f j % p = g j % p) :
    L.foldl (fun acc j => (acc + f j) % p) init =
    L.foldl (fun acc j => (acc + g j) % p) init := by
  induction L generalizing init with
  | nil => rfl
  | cons a t ih =>
    simp only [List.foldl_cons]
    have ha : (init + f a) % p = (init + g a) % p := by
      rw [Nat.add_mod, h a (List.mem_cons_self ..), ← Nat.add_mod]
    rw [ha]
    exact ih _ (fun j hj => h j (List.mem_cons_of_mem a hj))

theorem foldl_zero_mod {α : Type} (p : Nat) (L : List α) :
    L.foldl (fun acc _ => (acc + 0) % p) 0 = 0 := by
  induction L with
  | nil => rfl
  | cons a t ih =>
    simp only [List.foldl_cons, Nat.zero_add, Nat.zero_mod]
    exact ih

theorem foldl_sum_mod {α : Type} (p : Nat) (L : List α) (f g : α → Nat) :
    L.foldl (fun acc j => (acc + (f j + g j)) % p) 0 % p =
    (L.foldl (fun acc j => (acc + f j) % p) 0 +
     L.foldl (fun acc j => (acc + g j) % p) 0) % p := by
  induction L with
  | nil => simp
  | cons a t ih =>
    simp only [List.foldl_cons, Nat.zero_add]
    rw [foldl_add_mod p t (fun j => f j + g j) ((f a + g a) % p)]
    rw [Nat.add_mod (List.foldl (fun acc j => (acc + f j) % p) (f a % p) t)]
    rw [foldl_add_mod p t f (f a % p), foldl_add_mod p t g (g a % p)]
    rw [Nat.add_mod ((f a + g a) % p), Nat.mod_mod, ih, ← Nat.add_mod]
    rw [← Nat.add_mod]
    have hR : (f a % p + t.foldl (fun acc j => (acc + f j) % p) 0 +
              (g a % p + t.foldl (fun acc j => (acc + g j) % p) 0)) % p =
              (f a + g a + (t.foldl (fun acc j => (acc + f j) % p) 0 +
                            t.foldl (fun acc j => (acc + g j) % p) 0)) % p := by
      have hre : f a % p + t.foldl (fun acc j => (acc + f j) % p) 0 +
                 (g a % p + t.foldl (fun acc j => (acc + g j) % p) 0) =
                 (f a % p + g a % p) +
                 (t.foldl (fun acc j => (acc + f j) % p) 0 +
                  t.foldl (fun acc j => (acc + g j) % p) 0) := by omega
      rw [hre, Nat.add_mod (f a % p + g a % p), ← Nat.add_mod (f a) (g a), ← Nat.add_mod]
    rw [hR]

theorem foldl_scale_mod {α : Type} (p c : Nat) (L : List α) (f : α → Nat) :
    L.foldl (fun acc j => (acc + c * f j) % p) 0 % p =
    (c * L.foldl (fun acc j => (acc + f j) % p) 0) % p := by
  induction L with
  | nil => simp
  | cons a t ih =>
    simp only [List.foldl_cons, Nat.zero_add]
    rw [foldl_add_mod p t (fun j => c * f j) ((c * f a) % p)]
    rw [Nat.mul_mod c (List.foldl (fun acc j => (acc + f j) % p) (f a % p) t)]
    rw [foldl_add_mod p t f (f a % p)]
    rw [Nat.add_mod ((c * f a) % p), ih]
    simp only [Nat.mod_add_mod, Nat.add_mod_mod, Nat.mul_mod_mod]
    rw [← Nat.mul_add, Nat.mod_mul_mod]

/-- Dot product respects `VecEq` mod `p`. -/
theorem dotF_cong {p m : Nat} (a u v : Fin m → Nat) (h : ∀ j, u j % p = v j % p) :
    dotF p a u = dotF p a v := by
  unfold dotF
  apply foldl_mod_eq
  intro j _
  rw [Nat.mul_mod, h j, ← Nat.mul_mod]

/-- If `a` is orthogonal to every vector in `S`, then `dotF p a v % p = 0` for all `v ∈ InSpanF p S`. -/
theorem dotF_eq_zero_of_InSpanF {p m : Nat} {S : List (Fin m → Nat)}
    (a : Fin m → Nat) (horth : ∀ u ∈ S, dotF p a u % p = 0)
    {v : Fin m → Nat} (hv : InSpanF p S v) :
    dotF p a v % p = 0 := by
  induction hv with
  | zero =>
    unfold dotF
    have : (List.finRange m).foldl (fun acc j => (acc + a j * 0) % p) 0 =
           (List.finRange m).foldl (fun acc _ => (acc + 0) % p) 0 := by
      apply foldl_mod_eq; intro j _; simp
    rw [this, foldl_zero_mod, Nat.zero_mod]
  | add_smul c u hu w _ ih =>
    unfold dotF at horth ih ⊢
    have hsplit : (List.finRange m).foldl (fun acc j => (acc + a j * ((c * u j + w j) % p)) % p) 0 =
                  (List.finRange m).foldl (fun acc j => (acc + (c * (a j * u j) + a j * w j)) % p) 0 := by
      apply foldl_mod_eq
      intro j _
      rw [Nat.mul_mod (a j), Nat.mod_mod, ← Nat.mul_mod, Nat.mul_add]
      have : a j * (c * u j) = c * (a j * u j) := by
        rw [← Nat.mul_assoc, Nat.mul_comm (a j) c, Nat.mul_assoc]
      rw [this]
    rw [hsplit, foldl_sum_mod, Nat.add_mod, foldl_scale_mod]
    rw [ih, Nat.mul_mod, horth u hu, Nat.mul_zero, Nat.zero_mod, Nat.zero_add, Nat.zero_mod]
  | cong u v heq _ ih =>
    rw [← dotF_cong a u v heq]
    exact ih

/-- Split an element of `InSpanF p (x :: S)` into `c * x + w (mod p)` with `w ∈ InSpanF p S`. -/
theorem InSpanF_cons_decomp {p m : Nat} {x : Fin m → Nat} {S : List (Fin m → Nat)}
    {v : Fin m → Nat} (hv : InSpanF p (x :: S) v) :
    ∃ (c : Nat) (w : Fin m → Nat), InSpanF p S w ∧ ∀ j, v j % p = (c * x j + w j) % p := by
  induction hv with
  | zero =>
    exact ⟨0, fun _ => 0, InSpanF.zero, fun j => by simp⟩
  | add_smul d u hu w _ ih =>
    obtain ⟨c, w', hw', heq⟩ := ih
    rcases List.mem_cons.mp hu with rfl | huS
    · refine ⟨(d + c) % p, w', hw', ?_⟩
      intro j
      rw [Nat.mod_mod, Nat.add_mod (d * u j), heq j, ← Nat.add_mod]
      rw [Nat.add_mod ((d + c) % p * u j), Nat.mul_mod ((d + c) % p), Nat.mod_mod, ← Nat.mul_mod]
      rw [Nat.add_mul, ← Nat.add_mod, Nat.add_assoc]
    · refine ⟨c, fun j => (d * u j + w' j) % p, InSpanF.add_smul d u huS w' hw', ?_⟩
      intro j
      rw [Nat.mod_mod, Nat.add_mod (d * u j), heq j, ← Nat.add_mod]
      rw [Nat.add_mod (c * x j), Nat.mod_mod, ← Nat.add_mod]
      congr 1; omega
  | cong a b h _ ih =>
    obtain ⟨c, w', hw', heq⟩ := ih
    exact ⟨c, w', hw', fun j => by rw [← h j, heq j]⟩

/-- Steinitz exchange lemma over prime field `F_p`. -/
theorem steinitz_exchange {p m : Nat} (hp : IsPrime p) {x u : Fin m → Nat} {S : List (Fin m → Nat)}
    (hu_in : InSpanF p (x :: S) u) (hu_out : ¬ InSpanF p S u) :
    InSpanF p (u :: S) x := by
  obtain ⟨c, w, hw, heq⟩ := InSpanF_cons_decomp hu_in
  by_cases hc : c % p = 0
  · exfalso
    apply hu_out
    refine InSpanF.cong w u ?_ hw
    intro j
    rw [heq j, Nat.add_mod, Nat.mul_mod, hc, Nat.zero_mul, Nat.zero_mod, Nat.zero_add, Nat.mod_mod]
  · obtain ⟨inv, hinv⟩ := prime_exists_inv hp hc
    have hp2 : p ≥ 2 := hp.1
    let negInv := (p - inv % p) % p
    have hw' : InSpanF p (u :: S) (fun j => (negInv * w j) % p) :=
      InSpanF_smul negInv (InSpanF_mono (fun y hy => List.mem_cons_of_mem u hy) hw)
    have hcomb := InSpanF.add_smul inv u (List.mem_cons_self ..) _ hw'
    refine InSpanF.cong _ x ?_ hcomb
    intro j
    have h1 : (inv * u j + (negInv * w j) % p) % p =
              (inv * (c * x j + w j) + negInv * w j) % p := by
      rw [Nat.add_mod (inv * u j), Nat.mod_mod, Nat.mul_mod inv (u j), heq j, ← Nat.mul_mod]
      rw [← Nat.add_mod]
    rw [Nat.mod_mod, h1]
    have hcancel : (inv + negInv) % p = 0 := by
      dsimp [negInv]
      rw [Nat.add_mod_mod]
      have hlt : inv % p < p := Nat.mod_lt inv (by omega)
      have hsum : inv % p + (p - inv % p) = p := by omega
      have : (inv % p + (p - inv % p)) % p = 0 := by rw [hsum, Nat.mod_self]
      simpa [Nat.mod_add_mod] using this
    have h2 : inv * (c * x j + w j) + negInv * w j =
              (c * inv) * x j + (inv + negInv) * w j := by
      rw [Nat.mul_add, Nat.add_mul]
      have hci : inv * (c * x j) = c * inv * x j := by
        rw [← Nat.mul_assoc, Nat.mul_comm inv c]
      rw [hci, Nat.add_assoc]
    rw [h2, Nat.add_mod, Nat.mul_mod (c * inv), hinv, Nat.one_mul]
    rw [Nat.mul_mod (inv + negInv), hcancel, Nat.zero_mul, Nat.zero_mod, Nat.add_zero]
    simp

/-- Steinitz replacement on a list `S`: given `v ∈ span(A ++ S)` and `v ∉ span(A)`,
    replace one element of `S` by `v`, yielding `S'` with `S'.length + 1 = S.length`
    and `span(A ++ S) ⊆ span((v :: A) ++ S')`. -/
theorem steinitz_replace {p m : Nat} (hp : IsPrime p)
    (A S : List (Fin m → Nat)) (v : Fin m → Nat)
    (hin : InSpanF p (A ++ S) v) (hout : ¬ InSpanF p A v) :
    ∃ S' : List (Fin m → Nat), S'.length + 1 = S.length ∧
      ∀ w, InSpanF p (A ++ S) w → InSpanF p ((v :: A) ++ S') w := by
  induction S with
  | nil =>
    exfalso
    rw [List.append_nil] at hin
    exact hout hin
  | cons x t ih =>
    by_cases h_in_t : InSpanF p (A ++ t) v
    · obtain ⟨t', hlen, hcov⟩ := ih h_in_t
      refine ⟨x :: t', by simp [hlen], ?_⟩
      intro w hw
      apply InSpanF_trans _ hw
      intro y hy
      rcases List.mem_append.mp hy with hyA | hyxt
      · exact InSpanF_mem (List.mem_append_left _ (List.mem_cons_of_mem v hyA))
      · rcases List.mem_cons.mp hyxt with rfl | hyt
        · exact InSpanF_mem (List.mem_append_right _ (List.mem_cons_self ..))
        · have h1 := hcov y (InSpanF_mem (List.mem_append_right A hyt))
          exact InSpanF_mono (fun z hz => by
            rcases List.mem_append.mp hz with hz1 | hz2
            · exact List.mem_append_left _ hz1
            · exact List.mem_append_right _ (List.mem_cons_of_mem x hz2)) h1
    · have hv_cons : InSpanF p (x :: (A ++ t)) v :=
        InSpanF_mono (fun z hz => by
          rcases List.mem_append.mp hz with hzA | hzxt
          · exact List.mem_cons_of_mem x (List.mem_append_left t hzA)
          · rcases List.mem_cons.mp hzxt with rfl | hzt
            · exact List.mem_cons_self ..
            · exact List.mem_cons_of_mem x (List.mem_append_right A hzt)) hin
      have hx_in : InSpanF p (v :: (A ++ t)) x := steinitz_exchange hp hv_cons h_in_t
      refine ⟨t, by simp, ?_⟩
      intro w hw
      apply InSpanF_trans _ hw
      intro y hy
      rcases List.mem_append.mp hy with hyA | hyxt
      · exact InSpanF_mem (List.mem_append_left t (List.mem_cons_of_mem v hyA))
      · rcases List.mem_cons.mp hyxt with rfl | hyt
        · exact InSpanF_mono (fun z hz => by
            rcases List.mem_cons.mp hz with rfl | hzat
            · exact List.mem_append_left t (List.mem_cons_self ..)
            · rcases List.mem_append.mp hzat with hzA | hzt
              · exact List.mem_append_left t (List.mem_cons_of_mem v hzA)
              · exact List.mem_append_right _ hzt) hx_in
        · exact InSpanF_mem (List.mem_append_right _ hyt)

/-- Helper induction for `triangular_dual_card_le`. -/
theorem triangular_dual_aux {p m k : Nat} (hp : IsPrime p)
    (w h : Fin k → Fin m → Nat)
    (hdiag : ∀ i : Fin k, dotF p (h i) (w i) % p ≠ 0)
    (hlow : ∀ (i j : Fin k), j.val < i.val → dotF p (h i) (w j) % p = 0)
    (idx : Nat) (hidx : idx ≤ k)
    (A S : List (Fin m → Nat))
    (hA : ∀ u ∈ A, ∃ j : Fin k, j.val < idx ∧ u = w j)
    (hspan : ∀ i : Fin k, InSpanF p (A ++ S) (w i)) :
    k - idx ≤ S.length := by
  by_cases hdone : idx = k
  · omega
  · have hlt : idx < k := by omega
    let fi : Fin k := ⟨idx, hlt⟩
    have hout : ¬ InSpanF p A (w fi) := by
      intro hin
      have hzero : dotF p (h fi) (w fi) % p = 0 := by
        apply dotF_eq_zero_of_InSpanF (h fi) _ hin
        intro u hu
        obtain ⟨j, hjlt, rfl⟩ := hA u hu
        exact hlow fi j hjlt
      exact hdiag fi hzero
    obtain ⟨S', hlen, hcov⟩ := steinitz_replace hp A S (w fi) (hspan fi) hout
    have hA' : ∀ u ∈ (w fi :: A), ∃ j : Fin k, j.val < idx + 1 ∧ u = w j := by
      intro u hu
      rcases List.mem_cons.mp hu with rfl | huA
      · exact ⟨fi, by show idx < idx + 1; omega, rfl⟩
      · obtain ⟨j, hjlt, rfl⟩ := hA u huA
        exact ⟨j, by omega, rfl⟩
    have hspan' : ∀ i : Fin k, InSpanF p ((w fi :: A) ++ S') (w i) :=
      fun i => hcov (w i) (hspan i)
    have ih := triangular_dual_aux hp w h hdiag hlow (idx + 1) (by omega) (w fi :: A) S' hA' hspan'
    omega
  termination_by k - idx

/-- **Fundamental Dimension Theorem over `F_p`**:
    Any `k` vectors in `InSpanF p D` admitting lower-triangular dual functionals
    force `k ≤ D.length`. -/
theorem triangular_dual_card_le {p m k : Nat} (hp : IsPrime p)
    (w h : Fin k → Fin m → Nat)
    (hdiag : ∀ i : Fin k, dotF p (h i) (w i) % p ≠ 0)
    (hlow : ∀ (i j : Fin k), j.val < i.val → dotF p (h i) (w j) % p = 0)
    (D : List (Fin m → Nat))
    (hspan : ∀ i : Fin k, InSpanF p D (w i)) :
    k ≤ D.length := by
  have h1 := triangular_dual_aux hp w h hdiag hlow 0 (Nat.zero_le k) [] D
    (fun _ hu => nomatch hu) (fun i => by simpa using hspan i)
  omega

end SixBitLean
