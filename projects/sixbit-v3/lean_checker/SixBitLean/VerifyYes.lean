/-
  SixBitLean.VerifyYes — Formally verified "yes" dictionary witness checker in pure Lean 4 core.

  Verifies directly against the exact same `ValidDict progs cap D` specification used by
  `verifyTopCert_sound` ("no" certificates), proving:
    1. `verifyYes_sound`:
         `verifyYes progs cap budget wit = true → ValidDict progs cap wit.dict ∧ wit.dict.length ≤ budget`
    2. `yes_no_mutually_exclusive`:
         No corpus/cap/budget can simultaneously pass `verifyYes` and `verifyTopCert`.

  Zero external dependencies. Zero `sorry`.
-/
import SixBitLean.Spec
import SixBitLean.Eligibility
import SixBitLean.VerifyCore

namespace SixBitLean

/-- Witness for a "yes" decision:
    - `dict`: list of dictionary entries (each a `Word` = list of Unicode scalar values)
    - `shareLocs`: for each entry `e_k` in `dict`, witness `(f1, off1, f2, off2)` proving
      `e_k` occurs in two distinct files `f1 ≠ f2` (ignored for 1-char entries)
    - `parses`: for each file `progs[f]`, list of dictionary indices `idx < dict.length`
      whose concatenation equals `progs[f]`. -/
structure YesWitness where
  dict      : List Word
  shareLocs : List (Nat × Nat × Nat × Nat)
  parses    : List (List Nat)

/-- Check `sub` occurs at `off` in `s` via fast `isPrefixBool` on `s.drop off`. -/
def checkOccursAt (sub s : Word) (off : Nat) : Bool :=
  decide (off ≤ s.length) && isPrefixBool sub (s.drop off)

theorem checkOccursAt_sound (sub s : Word) (off : Nat)
    (h : checkOccursAt sub s off = true) : OccursAt sub s off := by
  unfold checkOccursAt at h
  simp only [Bool.and_eq_true, decide_eq_true_eq, isPrefixBool_iff] at h
  obtain ⟨hoff, hlen, htake⟩ := h
  rw [List.length_drop] at hlen
  exact ⟨by omega, htake⟩

/-- Check a single dictionary entry `e` is eligible under W2 + optional UTF-8 byte cap `cap`,
    using witness `(f1, off1, f2, off2)` when `e.length ≥ 2`. -/
def checkEntryEligible (progs : Corpus) (cap : Option Nat)
    (e : Word) (loc : Nat × Nat × Nat × Nat) : Bool :=
  let (f1, off1, f2, off2) := loc
  decide (e.length ≥ 1) &&
  !progs.contains e &&
  if e.length ≥ 2 then
    decide (f1 < progs.length) &&
    decide (f2 < progs.length) &&
    decide (f1 != f2) &&
    checkOccursAt e (progs.getD f1 []) off1 &&
    checkOccursAt e (progs.getD f2 []) off2 &&
    match cap with
    | none => true
    | some L => decide (utf8Len e ≤ L)
  else true

theorem checkEntryEligible_sound (progs : Corpus) (cap : Option Nat)
    (e : Word) (loc : Nat × Nat × Nat × Nat)
    (h : checkEntryEligible progs cap e loc = true) :
    Eligible progs cap e := by
  rcases loc with ⟨f1, off1, f2, off2⟩
  unfold checkEntryEligible at h
  simp only [Bool.and_eq_true, decide_eq_true_eq, Bool.not_eq_true'] at h
  obtain ⟨⟨hlen1, hnotmem⟩, hrest⟩ := h
  have hnotin : e ∉ progs := by
    intro hm
    have hc : progs.contains e = true := List.contains_iff_mem.mpr hm
    rw [hc] at hnotmem
    exact Bool.noConfusion hnotmem
  refine ⟨hlen1, hnotin, ?_⟩
  intro hlen2
  simp only [hlen2, ↓reduceIte, Bool.and_eq_true, decide_eq_true_eq, bne_iff_ne] at hrest
  obtain ⟨⟨⟨⟨⟨hf1, hf2⟩, hne⟩, hoc1⟩, hoc2⟩, hcap⟩ := hrest
  refine ⟨⟨f1, f2, hf1, hf2, hne,
           ⟨off1, checkOccursAt_sound e (progs.getD f1 []) off1 hoc1⟩,
           ⟨off2, checkOccursAt_sound e (progs.getD f2 []) off2 hoc2⟩⟩, ?_⟩
  cases cap with
  | none => trivial
  | some L => simpa using hcap

/-- Check that `parse` (indices into `D`) reconstructs `s` exactly. -/
def checkParse (D : List Word) (Darr : Array Word) (s : Word) (parse : List Nat) : Bool :=
  parse.all (fun idx => decide (idx < D.length)) &&
  ((parse.map (fun idx => Darr.getD idx [])).flatten == s)

theorem checkParse_sound (D : List Word) (s : Word) (parse : List Nat)
    (h : checkParse D D.toArray s parse = true) :
    Parses D s := by
  unfold checkParse at h
  simp only [Bool.and_eq_true, List.all_eq_true, decide_eq_true_eq, beq_iff_eq] at h
  obtain ⟨hbounds, hflat⟩ := h
  refine ⟨parse.map (fun idx => D.toArray.getD idx []), ?_, hflat⟩
  intro x hx
  rw [List.mem_map] at hx
  obtain ⟨idx, hidx_mem, rfl⟩ := hx
  rw [array_getD_toArray]
  exact getD_mem_of_lt D idx [] (hbounds idx hidx_mem)

/-- Top-level formally verified "yes" dictionary witness checker. -/
def verifyYes (progs : Corpus) (cap : Option Nat) (budget : Nat) (wit : YesWitness) : Bool :=
  let D := wit.dict
  let Darr := D.toArray
  decide (D.length ≤ budget) &&
  decide (wit.shareLocs.length == D.length) &&
  decide (wit.parses.length == progs.length) &&
  ((List.finRange D.length).all fun i =>
    checkEntryEligible progs cap (Darr.getD i.val []) (wit.shareLocs.getD i.val (0, 0, 0, 0))) &&
  ((List.finRange progs.length).all fun f =>
    checkParse D Darr (progs.getD f.val []) (wit.parses.getD f.val []))

/-- **MASTER "YES" SOUNDNESS THEOREM** (Zero `sorry`, pure Lean 4 core):
    If `verifyYes progs cap budget wit = true`, then `wit.dict` is a valid W2 shared dictionary
    for `progs` under optional byte cap `cap` with `|wit.dict| ≤ budget`. -/
theorem verifyYes_sound (progs : Corpus) (cap : Option Nat) (budget : Nat) (wit : YesWitness)
    (h : verifyYes progs cap budget wit = true) :
    ValidDict progs cap wit.dict ∧ wit.dict.length ≤ budget := by
  unfold verifyYes at h
  dsimp only at h
  simp only [Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq, List.all_eq_true] at h
  obtain ⟨⟨⟨⟨hlen, _⟩, _⟩, heligAll⟩, hparseAll⟩ := h
  refine ⟨⟨?_, ?_⟩, hlen⟩
  · intro e he
    obtain ⟨idx, hidx, hget⟩ := List.mem_iff_getElem.mp he
    have h1 := heligAll ⟨idx, hidx⟩ (List.mem_finRange _)
    rw [array_getD_toArray, getD_eq_getElem wit.dict idx [] hidx, hget] at h1
    exact checkEntryEligible_sound progs cap e _ h1
  · intro p hp
    obtain ⟨f, hf, hget⟩ := List.mem_iff_getElem.mp hp
    have h1 := hparseAll ⟨f, hf⟩ (List.mem_finRange _)
    rw [getD_eq_getElem progs f [] hf, hget] at h1
    exact checkParse_sound wit.dict p _ h1

/-- **FORMAL MUTUAL EXCLUSION ("YES" vs "NO")**:
    No corpus/cap/budget can simultaneously pass `verifyYes` and `verifyTopCert`. -/
theorem yes_no_mutually_exclusive (progs : Corpus) (cap : Option Nat) (budget : Nat)
    (wit : YesWitness) (tc : TopCert)
    (hyes : verifyYes progs cap budget wit = true)
    (hno  : verifyTopCert progs cap tc = true)
    (hK   : tc.refutes ≥ budget) : False := by
  obtain ⟨hvalid, hle⟩ := verifyYes_sound progs cap budget wit hyes
  exact verifyTopCert_sound progs cap tc hno ⟨wit.dict, hvalid, by omega⟩

#print axioms verifyYes_sound
#print axioms yes_no_mutually_exclusive

end SixBitLean
