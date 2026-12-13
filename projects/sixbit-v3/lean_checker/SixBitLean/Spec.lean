/-
  SixBitLean.Spec — Human-auditable mathematical specification of the
  Shared Dictionary Capacity problem under W2 (capped and uncapped).

  Zero external dependencies. Pure Lean 4 core.
-/

namespace SixBitLean

/-- A file / program / dictionary entry is a list of Unicode code points. -/
abbrev Word := List Nat

/-- A corpus is a list of files. -/
abbrev Corpus := List Word

/-- Exact RFC 3629 UTF-8 byte length of a Unicode scalar value. -/
def utf8CharBytes (cp : Nat) : Nat :=
  if cp < 0x80 then 1
  else if cp < 0x800 then 2
  else if cp < 0x10000 then 3
  else 4

/-- Exact UTF-8 byte length of a string represented as Unicode code points. -/
def utf8Len (w : Word) : Nat :=
  w.foldl (fun acc cp => acc + utf8CharBytes cp) 0

/-- `sub` occurs as a contiguous slice of `s` starting at offset `off`. -/
def OccursAt (sub s : Word) (off : Nat) : Prop :=
  off + sub.length ≤ s.length ∧ (s.drop off).take sub.length = sub

/-- `sub` occurs somewhere as a contiguous substring of `s`. -/
def OccursIn (sub s : Word) : Prop :=
  ∃ off, OccursAt sub s off

/-- `sub` occurs in at least two distinct files of `progs`. -/
def SharedAcrossTwo (progs : Corpus) (sub : Word) : Prop :=
  ∃ i j : Nat, i < progs.length ∧ j < progs.length ∧ i ≠ j ∧
    OccursIn sub (progs.getD i []) ∧ OccursIn sub (progs.getD j [])

/-- Eligibility of a dictionary entry `e` under witness rule W2 with optional UTF-8 byte cap. -/
def Eligible (progs : Corpus) (cap : Option Nat) (e : Word) : Prop :=
  e.length ≥ 1 ∧
  e ∉ progs ∧
  (e.length ≥ 2 →
    SharedAcrossTwo progs e ∧
    match cap with
    | none => True
    | some L => utf8Len e ≤ L)

/-- A dictionary `D` parses a string `s` if `s` is a concatenation of entries from `D`. -/
def Parses (D : List Word) (s : Word) : Prop :=
  ∃ pieces : List Word, (∀ x ∈ pieces, x ∈ D) ∧ pieces.flatten = s

/-- A valid W2 shared dictionary for `progs` under optional byte cap `cap`. -/
def ValidDict (progs : Corpus) (cap : Option Nat) (D : List Word) : Prop :=
  (∀ e ∈ D, Eligible progs cap e) ∧
  (∀ p ∈ progs, Parses D p)

/-- Helper: exact slice of `s` at `[i, j)`. -/
def slice (s : Word) (i j : Nat) : Word :=
  (s.drop i).take (j - i)

theorem slice_length (s : Word) (i j : Nat) (h1 : i ≤ j) (h2 : j ≤ s.length) :
    (slice s i j).length = j - i := by
  unfold slice
  rw [List.length_take, List.length_drop]
  omega

theorem occursAt_slice (s : Word) (i j : Nat) (h1 : i ≤ j) (h2 : j ≤ s.length) :
    OccursAt (slice s i j) s i := by
  refine ⟨?_, ?_⟩
  · rw [slice_length s i j h1 h2]; omega
  · rw [slice_length s i j h1 h2]; rfl

end SixBitLean
