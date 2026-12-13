/-
  SixBitLean.Eligibility — Certified fast linear-time Boolean checkers for substring
  occurrence, forced cuts, shared-length ceilings, and UTF-8 caps, with full soundness proofs.

  Zero external dependencies. Zero `sorry`.
-/
import SixBitLean.Spec
import SixBitLean.ForcedBlocks

namespace SixBitLean

/-- Fast prefix check on `List Nat`. -/
def isPrefixBool : Word → Word → Bool
  | [], _ => true
  | _ :: _, [] => false
  | a :: ta, b :: tb => (a == b) && isPrefixBool ta tb

theorem isPrefixBool_iff (sub s : Word) :
    isPrefixBool sub s = true ↔ sub.length ≤ s.length ∧ s.take sub.length = sub := by
  induction sub generalizing s with
  | nil => simp [isPrefixBool]
  | cons a ta ih =>
    cases s with
    | nil => simp [isPrefixBool]
    | cons b tb =>
      simp only [isPrefixBool, Bool.and_eq_true, beq_iff_eq, ih, List.length_cons, List.take_succ_cons]
      constructor
      · rintro ⟨rfl, hlen, htake⟩
        exact ⟨by omega, by rw [htake]⟩
      · rintro ⟨hlen, hcons⟩
        injection hcons with hab htake
        exact ⟨hab.symm, by omega, htake⟩

/-- Fast O(|s|) suffix-walk substring occurrence check. -/
def occursInBool (sub : Word) : Word → Bool
  | [] => sub.isEmpty
  | c :: t => isPrefixBool sub (c :: t) || occursInBool sub t

theorem occursInBool_iff (sub s : Word) :
    occursInBool sub s = true ↔ OccursIn sub s := by
  induction s with
  | nil =>
    unfold occursInBool OccursIn OccursAt
    cases sub with
    | nil => simp
    | cons a ta =>
      simp only [List.isEmpty_cons, Bool.false_eq_true, false_iff, not_exists, List.length_cons,
                 List.length_nil]
      intro off ⟨h, _⟩; omega
  | cons c t ih =>
    unfold occursInBool
    simp only [Bool.or_eq_true, isPrefixBool_iff, ih]
    constructor
    · rintro (⟨hlen, htake⟩ | ⟨off, hle, heq⟩)
      · exact ⟨0, by simpa using hlen, by simpa using htake⟩
      · exact ⟨off + 1, by simp [List.length_cons]; omega, by simpa using heq⟩
    · rintro ⟨off, hle, heq⟩
      cases off with
      | zero =>
        left
        exact ⟨by simpa using hle, by simpa using heq⟩
      | succ k =>
        right
        exact ⟨k, by simp [List.length_cons] at hle; omega, by simpa using heq⟩

/-- Check that `sub` does NOT occur in any file `progs[j]` with `j ≠ pidx` (for `j < bound`). -/
def absentFromOthersUpTo (progs : Corpus) (pidx : Nat) (sub : Word) : Nat → Bool
  | 0 => true
  | j + 1 =>
    (if j == pidx then true else !occursInBool sub (progs.getD j [])) &&
    absentFromOthersUpTo progs pidx sub j

theorem absentFromOthersUpTo_sound (progs : Corpus) (pidx : Nat) (sub : Word) (bound : Nat)
    (h : absentFromOthersUpTo progs pidx sub bound = true) :
    ∀ j, j < bound → j ≠ pidx → ¬ OccursIn sub (progs.getD j []) := by
  induction bound with
  | zero => intro j hj; omega
  | succ m ih =>
    simp only [absentFromOthersUpTo, Bool.and_eq_true] at h
    intro j hj hne
    by_cases hjm : j = m
    · subst hjm
      have hcond : (j == pidx) = false := by simp [hne]
      rw [hcond] at h
      simp only [Bool.false_eq_true, ↓reduceIte, Bool.not_eq_true'] at h
      intro hoc
      have ht := (occursInBool_iff sub (progs.getD j [])).mpr hoc
      rw [ht] at h
      exact Bool.noConfusion h.1
    · exact ih h.2 j (by omega) hne

/-- Check `sub` does NOT occur in any other file of `progs`. -/
def absentFromOthers (progs : Corpus) (pidx : Nat) (sub : Word) : Bool :=
  absentFromOthersUpTo progs pidx sub progs.length

theorem absentFromOthers_sound (progs : Corpus) (pidx : Nat) (sub : Word)
    (h : absentFromOthers progs pidx sub = true) :
    ∀ j, j < progs.length → j ≠ pidx → ¬ OccursIn sub (progs.getD j []) :=
  absentFromOthersUpTo_sound progs pidx sub progs.length h

-- ============================================================================
-- O(1)-Average Formally Verified Corpus Suffix Index (16381 bigram buckets)
-- ============================================================================

theorem array_setIfInBounds_size {α : Type} (arr : Array α) (h : Nat) (v : α) :
    (arr.setIfInBounds h v).size = arr.size := by
  unfold Array.setIfInBounds
  split <;> simp

theorem array_getD_setIfInBounds_self {α : Type} (arr : Array α) (h : Nat) (v d : α)
    (hlt : h < arr.size) :
    (arr.setIfInBounds h v).getD h d = v := by
  unfold Array.setIfInBounds Array.getD
  simp [hlt]

theorem array_getD_setIfInBounds_ne {α : Type} (arr : Array α) (h idx : Nat) (v d : α)
    (hlt : h < arr.size) (hne : h ≠ idx) :
    (arr.setIfInBounds h v).getD idx d = arr.getD idx d := by
  unfold Array.setIfInBounds Array.getD
  simp only [hlt, ↓reduceDIte, Array.size_set]
  by_cases hi : idx < arr.size
  · simp [hi, hne]
  · simp [hi]

def bigramHash (c0 c1 : Nat) : Nat := (c0 * 257 + c1) % 16381

/-- Insert all suffixes of length ≥ 2 of `s` (tagged with `pidx`) into a 16381-bucket array. -/
def insertWordSuffixes (pidx : Nat) :
    Word → Array (List (Nat × Word)) → Array (List (Nat × Word))
  | [], arr => arr
  | [_], arr => arr
  | c0 :: c1 :: rest, arr =>
    let h := bigramHash c0 c1
    let w := c0 :: c1 :: rest
    insertWordSuffixes pidx (c1 :: rest) (arr.setIfInBounds h ((pidx, w) :: arr.getD h []))

theorem insertWordSuffixes_spec (pidx : Nat) (s : Word)
    (arr : Array (List (Nat × Word))) (hsz : arr.size = 16381) :
    (insertWordSuffixes pidx s arr).size = 16381 ∧
    (∀ (b : Nat) (x : Nat × Word), x ∈ arr.getD b [] →
      x ∈ (insertWordSuffixes pidx s arr).getD b []) ∧
    (∀ (c0 c1 : Nat) (rest : Word), OccursIn (c0 :: c1 :: rest) s →
      ∃ suf, (pidx, suf) ∈ (insertWordSuffixes pidx s arr).getD (bigramHash c0 c1) [] ∧
        isPrefixBool (c0 :: c1 :: rest) suf = true) := by
  induction s generalizing arr with
  | nil =>
    refine ⟨hsz, fun _ _ hx => hx, fun c0 c1 rest hoc => ?_⟩
    obtain ⟨off, hle, _⟩ := hoc
    simp at hle
  | cons a tail ih =>
    cases tail with
    | nil =>
      refine ⟨hsz, fun _ _ hx => hx, fun c0 c1 rest hoc => ?_⟩
      obtain ⟨off, hle, _⟩ := hoc
      simp at hle; omega
    | cons a1 tail2 =>
      let h := bigramHash a a1
      have hh : h < arr.size := by
        dsimp only [h, bigramHash]
        have := Nat.mod_lt (a * 257 + a1) (by omega : 0 < 16381); omega
      let arr1 := arr.setIfInBounds h ((pidx, a :: a1 :: tail2) :: arr.getD h [])
      have hsz1 : arr1.size = 16381 := by
        dsimp [arr1]; rw [array_setIfInBounds_size, hsz]
      obtain ⟨hszR, hmonoR, hoccR⟩ := ih arr1 hsz1
      refine ⟨hszR, ?_, ?_⟩
      · intro b x hx
        apply hmonoR b x
        dsimp [arr1]
        by_cases heq : h = b
        · subst heq; rw [array_getD_setIfInBounds_self arr h _ [] hh]; exact List.mem_cons_of_mem _ hx
        · rw [array_getD_setIfInBounds_ne arr h b _ [] hh heq]; exact hx
      · intro c0 c1 rest hoc
        obtain ⟨off, hle, htake⟩ := hoc
        cases off with
        | zero =>
          simp only [List.drop_zero, List.length_cons, List.take_succ_cons] at htake
          injection htake with ha0 htake1
          injection htake1 with ha1 htake2
          subst ha0; subst ha1
          refine ⟨a :: a1 :: tail2, ?_, ?_⟩
          · apply hmonoR (bigramHash a a1) (pidx, a :: a1 :: tail2)
            dsimp [arr1, h]
            rw [array_getD_setIfInBounds_self arr (bigramHash a a1) _ [] hh]
            exact List.mem_cons_self ..
          · rw [isPrefixBool_iff]
            refine ⟨by simp at hle ⊢; omega, ?_⟩
            simp only [List.length_cons, List.take_succ_cons, htake2]
        | succ k =>
          have hoc' : OccursIn (c0 :: c1 :: rest) (a1 :: tail2) := by
            refine ⟨k, ?_, ?_⟩
            · simp only [List.length_cons] at hle ⊢; omega
            · simpa [List.drop_succ_cons] using htake
          exact hoccR c0 c1 rest hoc'

def insertCorpusSuffixes (progs : Corpus) (base : Nat)
    (arr : Array (List (Nat × Word))) : Array (List (Nat × Word)) :=
  match progs with
  | [] => arr
  | s :: rest => insertCorpusSuffixes rest (base + 1) (insertWordSuffixes base s arr)

theorem insertCorpusSuffixes_spec (progs : Corpus) (base : Nat)
    (arr : Array (List (Nat × Word))) (hsz : arr.size = 16381) :
    (insertCorpusSuffixes progs base arr).size = 16381 ∧
    (∀ (b : Nat) (x : Nat × Word), x ∈ arr.getD b [] →
      x ∈ (insertCorpusSuffixes progs base arr).getD b []) ∧
    (∀ j < progs.length, ∀ (c0 c1 : Nat) (rest : Word),
      OccursIn (c0 :: c1 :: rest) (progs.getD j []) →
      ∃ suf, (base + j, suf) ∈ (insertCorpusSuffixes progs base arr).getD (bigramHash c0 c1) [] ∧
        isPrefixBool (c0 :: c1 :: rest) suf = true) := by
  induction progs generalizing base arr with
  | nil =>
    exact ⟨hsz, fun _ _ hx => hx, fun j hj => by simp at hj⟩
  | cons s rest ih =>
    obtain ⟨hsz1, hmono1, hocc1⟩ := insertWordSuffixes_spec base s arr hsz
    obtain ⟨hszR, hmonoR, hoccR⟩ := ih (base + 1) (insertWordSuffixes base s arr) hsz1
    refine ⟨hszR, fun b x hx => hmonoR b x (hmono1 b x hx), ?_⟩
    intro j hj c0 c1 wrest hoc
    cases j with
    | zero =>
      simp only [List.getD_cons_zero] at hoc
      obtain ⟨suf, hmem, hpref⟩ := hocc1 c0 c1 wrest hoc
      exact ⟨suf, by simpa [insertCorpusSuffixes] using hmonoR (bigramHash c0 c1) (base, suf) hmem, hpref⟩
    | succ k =>
      simp only [List.getD_cons_succ] at hoc
      have hk : k < rest.length := by simp at hj; omega
      obtain ⟨suf, hmem, hpref⟩ := hoccR k hk c0 c1 wrest hoc
      have hidx : base + 1 + k = base + (k + 1) := by omega
      rw [hidx] at hmem
      exact ⟨suf, hmem, hpref⟩

/-- Build the 16381-bucket bigram suffix index for a corpus ONCE per certificate. -/
def buildSuffixIndex (progs : Corpus) : Array (List (Nat × Word)) :=
  insertCorpusSuffixes progs 0 (Array.replicate 16381 [])

/-- O(1)-average certified absence check using the precomputed `SuffixIndex`. -/
def absentFromOthersIndexed (sidx : Array (List (Nat × Word))) (progs : Corpus)
    (pidx : Nat) (sub : Word) : Bool :=
  match sub with
  | c0 :: c1 :: _ =>
    let bucket := sidx.getD (bigramHash c0 c1) []
    bucket.all fun entry => (entry.1 == pidx) || !isPrefixBool sub entry.2
  | _ => absentFromOthers progs pidx sub

theorem absentFromOthersIndexed_sound (progs : Corpus) (pidx : Nat) (sub : Word)
    (h : absentFromOthersIndexed (buildSuffixIndex progs) progs pidx sub = true) :
    ∀ j, j < progs.length → j ≠ pidx → ¬ OccursIn sub (progs.getD j []) := by
  cases sub with
  | nil => exact absentFromOthers_sound progs pidx [] h
  | cons c0 tail =>
    cases tail with
    | nil => exact absentFromOthers_sound progs pidx [c0] h
    | cons c1 rest =>
      intro j hj hne hoc
      have hspec := (insertCorpusSuffixes_spec progs 0 (Array.replicate 16381 []) (by simp)).2.2
      obtain ⟨suf, hmem, hpref⟩ := hspec j hj c0 c1 rest hoc
      simp only [Nat.zero_add] at hmem
      unfold absentFromOthersIndexed at h
      rw [List.all_eq_true] at h
      have hchk := h (j, suf) hmem
      simp only [Bool.or_eq_true, beq_iff_eq, Bool.not_eq_true'] at hchk
      rcases hchk with heq | hnot
      · exact hne heq
      · rw [hpref] at hnot; exact Bool.noConfusion hnot

/-- Prefix absence implies no longer string can be shared across two distinct files. -/
theorem not_shared_of_absent_prefix (progs : Corpus) (pidx : Nat) (s : Word)
    (i len j : Nat) (h1 : i + len ≤ j) (h2 : j ≤ s.length)
    (habs : ∀ k, k < progs.length → k ≠ pidx → ¬ OccursIn (slice s i (i + len)) (progs.getD k [])) :
    ¬ SharedAcrossTwo progs (slice s i j) := by
  intro ⟨i1, i2, hi1, hi2, hne, hoc1, hoc2⟩
  have hpref : OccursIn (slice s i (i + len)) (slice s i j) := by
    refine ⟨0, ?_, ?_⟩
    · rw [slice_length s i (i + len) (by omega) (by omega), slice_length s i j (by omega) h2]
      omega
    · rw [slice_length s i (i + len) (by omega) (by omega)]
      unfold slice
      rw [List.drop_zero, List.take_take]
      congr 1
      omega
  by_cases heq : i1 = pidx
  · exact habs i2 hi2 (fun h => hne (by omega)) (occursIn_trans hpref hoc2)
  · exact habs i1 hi1 heq (occursIn_trans hpref hoc1)

/-- Certified Boolean checker for `IsForcedCut progs pidx k`. -/
def checkForcedCut (progs : Corpus) (pidx k : Nat) : Bool :=
  let s := progs.getD pidx []
  if k == 0 || k == s.length then true
  else if k < s.length then
    absentFromOthers progs pidx (slice s (k - 1) (k + 1))
  else false

theorem checkForcedCut_sound (progs : Corpus) (pidx k : Nat)
    (h : checkForcedCut progs pidx k = true) :
    IsForcedCut progs pidx k := by
  unfold checkForcedCut at h
  dsimp only at h
  unfold IsForcedCut
  dsimp only
  by_cases h0 : k = 0
  · exact Or.inl h0
  · by_cases hlen : k = (progs.getD pidx []).length
    · exact Or.inr (Or.inl hlen)
    · have hcond : (k == 0 || k == (progs.getD pidx []).length) = false := by
        rw [Bool.or_eq_false_iff, beq_eq_false_iff_ne, beq_eq_false_iff_ne]
        exact ⟨h0, hlen⟩
      rw [hcond] at h
      simp only [Bool.false_eq_true, ↓reduceIte] at h
      split at h
      · next hlt =>
        exact Or.inr (Or.inr ⟨by omega, hlt, absentFromOthers_sound progs pidx _ h⟩)
      · contradiction

/-- A block location `(pidx, start, stop)` in `progs`. -/
structure BlockLoc where
  pidx : Nat
  start : Nat
  stop : Nat
  deriving Repr, DecidableEq

/-- Extract the block word at `loc`. -/
def BlockLoc.word (progs : Corpus) (loc : BlockLoc) : Word :=
  slice (progs.getD loc.pidx []) loc.start loc.stop

/-- Check that `loc` is a valid forced block in `progs`. -/
def checkForcedBlock (progs : Corpus) (loc : BlockLoc) : Bool :=
  decide (loc.pidx < progs.length) &&
  decide (loc.start ≤ loc.stop) &&
  decide (loc.stop ≤ (progs.getD loc.pidx []).length) &&
  checkForcedCut progs loc.pidx loc.start &&
  checkForcedCut progs loc.pidx loc.stop

theorem checkForcedBlock_parses (progs : Corpus) (cap : Option Nat) (D : List Word)
    (hvalid : ValidDict progs cap D) (loc : BlockLoc)
    (hchk : checkForcedBlock progs loc = true) :
    Parses D (loc.word progs) := by
  unfold checkForcedBlock at hchk
  simp only [Bool.and_eq_true, decide_eq_true_eq] at hchk
  obtain ⟨⟨⟨⟨hpidx, hstart⟩, hstop⟩, hcutL⟩, hcutR⟩ := hchk
  exact forced_block_parses progs cap D hvalid loc.pidx loc.start loc.stop
    hpidx hstart hstop
    (checkForcedCut_sound progs loc.pidx loc.start hcutL)
    (checkForcedCut_sound progs loc.pidx loc.stop hcutR)

/-- Check that `maxL` is a valid upper bound on the shared length starting at offset `i` of `b`. -/
def checkMaxSharedAt (progs : Corpus) (pidx : Nat) (b : Word) (i maxL : Nat) : Bool :=
  if i + maxL < b.length then
    absentFromOthers progs pidx (slice b i (i + maxL + 1))
  else true

theorem checkMaxSharedAt_sound (progs : Corpus) (pidx : Nat) (b : Word) (i maxL j : Nat)
    (hchk : checkMaxSharedAt progs pidx b i maxL = true)
    (hj_gt : j > i + maxL) (hj_le : j ≤ b.length) :
    ¬ SharedAcrossTwo progs (slice b i j) := by
  unfold checkMaxSharedAt at hchk
  have hlt : i + maxL < b.length := by omega
  simp only [hlt, ↓reduceIte] at hchk
  have habs := absentFromOthers_sound progs pidx (slice b i (i + maxL + 1)) hchk
  have h1 : i + (maxL + 1) ≤ j := by omega
  have heq : i + (maxL + 1) = i + maxL + 1 := by omega
  rw [← heq] at habs
  exact not_shared_of_absent_prefix progs pidx b i (maxL + 1) j h1 hj_le habs

/-- Check if `w` is excluded by whole-file rule or UTF-8 byte cap. -/
def isIneligibleSimple (progs : Corpus) (cap : Option Nat) (w : Word) : Bool :=
  progs.contains w ||
  (w.length ≥ 2 && match cap with | none => false | some L => utf8Len w > L)

theorem not_eligible_of_isIneligibleSimple (progs : Corpus) (cap : Option Nat) (w : Word)
    (h : isIneligibleSimple progs cap w = true) : ¬ Eligible progs cap w := by
  unfold isIneligibleSimple at h
  intro helig
  simp only [Bool.or_eq_true, Bool.and_eq_true, decide_eq_true_eq] at h
  rcases h with hmem | ⟨hlen, hcap⟩
  · have hmem' : w ∈ progs := by simpa [List.contains_iff_mem] using hmem
    exact helig.2.1 hmem'
  · have h2 := (helig.2.2 hlen).2
    cases cap with
    | none => simp at hcap
    | some L =>
      simp only [decide_eq_true_eq] at hcap
      omega

/-- Fast indexed forced-cut checker. -/
def checkForcedCutIdx (sidx : Array (List (Nat × Word))) (progs : Corpus) (pidx k : Nat) : Bool :=
  let s := progs.getD pidx []
  if k == 0 || k == s.length then true
  else if k < s.length then
    absentFromOthersIndexed sidx progs pidx (slice s (k - 1) (k + 1))
  else false

theorem checkForcedCutIdx_sound (progs : Corpus) (pidx k : Nat)
    (h : checkForcedCutIdx (buildSuffixIndex progs) progs pidx k = true) :
    IsForcedCut progs pidx k := by
  unfold checkForcedCutIdx at h
  dsimp only at h
  unfold IsForcedCut
  dsimp only
  by_cases h0 : k = 0
  · exact Or.inl h0
  · by_cases hlen : k = (progs.getD pidx []).length
    · exact Or.inr (Or.inl hlen)
    · have hcond : (k == 0 || k == (progs.getD pidx []).length) = false := by
        rw [Bool.or_eq_false_iff, beq_eq_false_iff_ne, beq_eq_false_iff_ne]
        exact ⟨h0, hlen⟩
      rw [hcond] at h
      simp only [Bool.false_eq_true, ↓reduceIte] at h
      split at h
      · next hlt =>
        exact Or.inr (Or.inr ⟨by omega, hlt, absentFromOthersIndexed_sound progs pidx _ h⟩)
      · contradiction

/-- Fast indexed forced-block checker. -/
def checkForcedBlockIdx (sidx : Array (List (Nat × Word))) (progs : Corpus) (loc : BlockLoc) : Bool :=
  decide (loc.pidx < progs.length) &&
  decide (loc.start ≤ loc.stop) &&
  decide (loc.stop ≤ (progs.getD loc.pidx []).length) &&
  checkForcedCutIdx sidx progs loc.pidx loc.start &&
  checkForcedCutIdx sidx progs loc.pidx loc.stop

theorem checkForcedBlockIdx_parses (progs : Corpus) (cap : Option Nat) (D : List Word)
    (hvalid : ValidDict progs cap D) (loc : BlockLoc)
    (hchk : checkForcedBlockIdx (buildSuffixIndex progs) progs loc = true) :
    Parses D (loc.word progs) := by
  unfold checkForcedBlockIdx at hchk
  simp only [Bool.and_eq_true, decide_eq_true_eq] at hchk
  obtain ⟨⟨⟨⟨hpidx, hstart⟩, hstop⟩, hcutL⟩, hcutR⟩ := hchk
  exact forced_block_parses progs cap D hvalid loc.pidx loc.start loc.stop
    hpidx hstart hstop
    (checkForcedCutIdx_sound progs loc.pidx loc.start hcutL)
    (checkForcedCutIdx_sound progs loc.pidx loc.stop hcutR)

/-- Fast indexed max-shared ceiling checker. -/
def checkMaxSharedAtIdx (sidx : Array (List (Nat × Word))) (progs : Corpus)
    (pidx : Nat) (b : Word) (i maxL : Nat) : Bool :=
  if i + maxL < b.length then
    absentFromOthersIndexed sidx progs pidx (slice b i (i + maxL + 1))
  else true

theorem checkMaxSharedAtIdx_sound (progs : Corpus) (pidx : Nat) (b : Word) (i maxL j : Nat)
    (hchk : checkMaxSharedAtIdx (buildSuffixIndex progs) progs pidx b i maxL = true)
    (hj_gt : j > i + maxL) (hj_le : j ≤ b.length) :
    ¬ SharedAcrossTwo progs (slice b i j) := by
  unfold checkMaxSharedAtIdx at hchk
  have hlt : i + maxL < b.length := by omega
  simp only [hlt, ↓reduceIte] at hchk
  have habs := absentFromOthersIndexed_sound progs pidx (slice b i (i + maxL + 1)) hchk
  have h1 : i + (maxL + 1) ≤ j := by omega
  have heq : i + (maxL + 1) = i + maxL + 1 := by omega
  rw [← heq] at habs
  exact not_shared_of_absent_prefix progs pidx b i (maxL + 1) j h1 hj_le habs

end SixBitLean
