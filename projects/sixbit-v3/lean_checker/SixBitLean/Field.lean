/-
  SixBitLean.Field — Prime-field arithmetic over F_p (pure Lean 4 core).

  Provides:
  - Prime verification (`checkPrime` + `checkPrime_sound`)
  - Extended Euclidean inverse mod prime `p` (`prime_exists_inv`, `prime_dvd_mul`)
  - Vector operations, linear combinations, and F_p-span
-/

namespace SixBitLean

/-- Structural primality predicate: `p ≥ 2` and no divisor `2 ≤ d < p`. -/
def IsPrime (p : Nat) : Prop :=
  p ≥ 2 ∧ ∀ d, 2 ≤ d → d < p → p % d ≠ 0

/-- Check no divisor in `[d, limit]` divides `p`. -/
def noDivInRange (p d limit : Nat) : Bool :=
  if d > limit then true
  else if p % d == 0 then false
  else noDivInRange p (d + 1) limit
  termination_by limit + 1 - d

/-- Certified trial-division primality check (fast for p ≤ 10^10, √p ≤ 10^5). -/
def checkPrime (p : Nat) : Bool :=
  if p < 2 then false
  else if p == 2 then true
  else if p % 2 == 0 then false
  else noDivInRange p 3 (Nat.sqrt p)

theorem noDivInRange_sound (p d lim : Nat) (h : noDivInRange p d lim = true) :
    ∀ k, d ≤ k → k ≤ lim → p % k ≠ 0 := by
  intro k hdk hkl
  unfold noDivInRange at h
  split at h
  · omega
  · split at h
    · contradiction
    · by_cases heq : k = d
      · subst heq
        intro hmod
        have : (p % k == 0) = true := by simp [hmod]
        contradiction
      · exact noDivInRange_sound p (d + 1) lim h k (by omega) hkl
  termination_by lim + 1 - d

theorem checkPrime_sound (p : Nat) (h : checkPrime p = true) : IsPrime p := by
  unfold checkPrime at h
  by_cases hp2 : p < 2
  · simp [hp2] at h
  · by_cases heq2 : p = 2
    · subst heq2
      exact ⟨by omega, fun d hd1 hd2 => by omega⟩
    · by_cases heven : p % 2 = 0
      · simp [hp2, heq2, heven] at h
      · have hno : noDivInRange p 3 (Nat.sqrt p) = true := by
          simp [hp2, heq2, heven] at h
          exact h
        refine ⟨by omega, ?_⟩
        intro d hd1 hd2 hmod
        have hnd := noDivInRange_sound p 3 (Nat.sqrt p) hno
        by_cases hdeq2 : d = 2
        · subst hdeq2; exact heven hmod
        · by_cases hdle : d ≤ Nat.sqrt p
          · exact hnd d (by omega) hdle hmod
          · have hq_mul : d * (p / d) = p := by
              have := Nat.div_add_mod p d
              rw [hmod, Nat.add_zero] at this
              exact this
            have hq_ge2 : 2 ≤ p / d := by
              match hq : p / d with
              | 0 => rw [hq, Nat.mul_zero] at hq_mul; omega
              | 1 => rw [hq, Nat.mul_one] at hq_mul; omega
              | k + 2 => omega
            have hq_le : p / d ≤ Nat.sqrt p := by
              have hsq : p < (Nat.sqrt p + 1) * (Nat.sqrt p + 1) := by
                simpa [Nat.succ_eq_add_one] using Nat.lt_succ_sqrt p
              by_cases hgt : Nat.sqrt p + 1 ≤ p / d
              · have hd_gt : Nat.sqrt p + 1 ≤ d := by omega
                have hmul := Nat.mul_le_mul hd_gt hgt
                rw [hq_mul] at hmul
                omega
              · omega
            have hq_mod : p % (p / d) = 0 := by
              have h1 : (d * (p / d)) % (p / d) = 0 := Nat.mul_mod_left d (p / d)
              rwa [hq_mul] at h1
            by_cases hq2 : p / d = 2
            · rw [hq2] at hq_mod; exact heven hq_mod
            · exact hnd (p / d) (by omega) hq_le hq_mod

/-- Self-contained Bézout extended GCD over `Int` for `a, b : Nat`. -/
def extGcd (a b : Nat) : Int × Int :=
  if h : b = 0 then (1, 0)
  else
    let r := extGcd b (a % b)
    (r.2, r.1 - ((a / b : Nat) : Int) * r.2)
  termination_by b
  decreasing_by exact Nat.mod_lt a (Nat.pos_of_ne_zero h)

theorem extGcd_spec (a b : Nat) :
    (a : Int) * (extGcd a b).1 + (b : Int) * (extGcd a b).2 = (Nat.gcd a b : Int) := by
  unfold extGcd
  split
  · next h => subst h; simp
  · next h =>
    have ih := extGcd_spec b (a % b)
    have hgcd : Nat.gcd a b = Nat.gcd b (a % b) := by
      rw [Nat.gcd_comm a b, Nat.gcd_rec b a, Nat.gcd_comm]
    have hdiv_nat : b * (a / b) + a % b = a := Nat.div_add_mod a b
    have hdiv : (a : Int) = (b : Int) * ((a / b : Nat) : Int) + ((a % b : Nat) : Int) := by
      have : ((b * (a / b) + a % b : Nat) : Int) = (a : Int) := congrArg Int.ofNat hdiv_nat
      simpa [Int.natCast_add, Int.natCast_mul] using this.symm
    rw [hgcd, ← ih]
    dsimp only
    generalize extGcd b (a % b) = r
    have h1 : ((b : Int) * ((a / b : Nat) : Int) + ((a % b : Nat) : Int)) * r.2 =
              (b : Int) * ((a / b : Nat) : Int) * r.2 + ((a % b : Nat) : Int) * r.2 := Int.add_mul _ _ _
    have h2 : (b : Int) * (r.1 - ((a / b : Nat) : Int) * r.2) =
              (b : Int) * r.1 - (b : Int) * (((a / b : Nat) : Int) * r.2) := Int.mul_sub _ _ _
    have h3 : (b : Int) * (((a / b : Nat) : Int) * r.2) = (b : Int) * ((a / b : Nat) : Int) * r.2 :=
      (Int.mul_assoc _ _ _).symm
    rw [hdiv, h1, h2, h3]
    omega
  termination_by b
  decreasing_by exact Nat.mod_lt a (Nat.pos_of_ne_zero ‹_›)

theorem prime_gcd_one {p a : Nat} (hp : IsPrime p) (ha : a % p ≠ 0) :
    Nat.gcd a p = 1 := by
  have hp_pos : 0 < p := by have := hp.1; omega
  have hle : Nat.gcd a p ≤ p := Nat.gcd_le_right a hp_pos
  have hpos : 0 < Nat.gcd a p := Nat.gcd_pos_of_pos_right a hp_pos
  have hne : Nat.gcd a p ≠ p := by
    intro heq
    have hdvd : p ∣ a := heq ▸ Nat.gcd_dvd_left a p
    exact ha (Nat.mod_eq_zero_of_dvd hdvd)
  by_cases h1 : Nat.gcd a p = 1
  · exact h1
  · exfalso
    have hdvd : Nat.gcd a p ∣ p := Nat.gcd_dvd_right a p
    exact hp.2 (Nat.gcd a p) (by omega) (by omega) (Nat.mod_eq_zero_of_dvd hdvd)

/-- Existence of multiplicative inverse mod prime `p` for any `a % p ≠ 0`. -/
theorem prime_exists_inv {p a : Nat} (hp : IsPrime p) (ha : a % p ≠ 0) :
    ∃ inv : Nat, (a * inv) % p = 1 := by
  have hp2 : p ≥ 2 := hp.1
  have hgcd := prime_gcd_one hp ha
  have hbez := extGcd_spec a p
  rw [hgcd] at hbez
  let gA : Int := (extGcd a p).1
  let gB : Int := (extGcd a p).2
  let invI : Int := gA % (p : Int)
  have hinv_nonneg : 0 ≤ invI := Int.emod_nonneg gA (by omega)
  let inv : Nat := invI.toNat
  refine ⟨inv, ?_⟩
  have hinv_cast : (inv : Int) = invI := Int.toNat_of_nonneg hinv_nonneg
  have hmod_int : (((a * inv : Nat) : Int) % (p : Int)) = (1 : Int) % (p : Int) := by
    have h1 : ((a * inv : Nat) : Int) = (a : Int) * invI := by
      rw [Int.natCast_mul, hinv_cast]
    rw [h1]
    have h2 : ((a : Int) * (gA % (p : Int))) % (p : Int) = ((a : Int) * gA) % (p : Int) := by
      rw [Int.mul_emod, Int.emod_emod, ← Int.mul_emod]
    rw [h2]
    have h3 : (a : Int) * gA = (1 : Int) + (p : Int) * (-gB) := by
      have : (p : Int) * (-gB) = -((p : Int) * gB) := Int.mul_neg _ _
      have hbez' : (a : Int) * gA + (p : Int) * gB = 1 := hbez
      omega
    rw [h3, Int.add_mul_emod_self_left]
  have h1mod : (1 : Int) % (p : Int) = (1 : Int) := Int.emod_eq_of_lt (by omega) (by omega)
  rw [h1mod] at hmod_int
  have hnat : ((a * inv % p : Nat) : Int) = (1 : Int) := by
    have hcast : ((a * inv % p : Nat) : Int) = ((a * inv : Nat) : Int) % (p : Int) := by omega
    rw [hcast, hmod_int]
  exact Int.ofNat.inj hnat

/-- Euclid's lemma for `IsPrime`: if `(a * b) % p = 0`, then `a % p = 0 ∨ b % p = 0`. -/
theorem prime_dvd_mul {p a b : Nat} (hp : IsPrime p) (h : (a * b) % p = 0) :
    a % p = 0 ∨ b % p = 0 := by
  by_cases ha : a % p = 0
  · exact Or.inl ha
  · right
    obtain ⟨inv, hinv⟩ := prime_exists_inv hp ha
    have h1 : (inv * (a * b)) % p = 0 := by
      rw [Nat.mul_mod, h, Nat.mul_zero, Nat.zero_mod]
    have h2 : (inv * (a * b)) % p = ((a * inv) * b) % p := by
      have : inv * (a * b) = (a * inv) * b := by
        rw [Nat.mul_comm a inv, Nat.mul_assoc]
      rw [this]
    rw [h2, Nat.mul_mod, hinv, Nat.one_mul, Nat.mod_mod] at h1
    exact h1

/-- Vector operations over F_p represented as `List Nat` of fixed dimension `m`. -/
def vecZero (m : Nat) : List Nat := List.replicate m 0

def vecAdd (p : Nat) (u v : List Nat) : List Nat :=
  List.zipWith (fun x y => (x + y) % p) u v

def vecScale (p c : Nat) (u : List Nat) : List Nat :=
  u.map (fun x => (c * x) % p)

def vecDot (p : Nat) (u v : List Nat) : Nat :=
  (List.zipWith (fun x y => (x * y) % p) u v).foldl (fun acc z => (acc + z) % p) 0

/-- Linear combination `Σ_i coeffs[i] * vecs[i] mod p`. -/
def linComb (p m : Nat) (coeffs : List Nat) (vecs : List (List Nat)) : List Nat :=
  (List.zipWith (fun c v => vecScale p c v) coeffs vecs).foldl (vecAdd p) (vecZero m)

/-- Componentwise equivalence of two vectors modulo `p`. -/
def VecEqMod (p : Nat) (u v : List Nat) : Prop :=
  u.length = v.length ∧ ∀ i, i < u.length → u.getD i 0 % p = v.getD i 0 % p

/-- `target` lies in the F_p-span of `S` (dimension `m`). -/
def InSpan (p m : Nat) (S : List (List Nat)) (target : List Nat) : Prop :=
  ∃ coeffs : List Nat, coeffs.length = S.length ∧ VecEqMod p (linComb p m coeffs S) target

end SixBitLean
