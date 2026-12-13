/-
  SixBitLean.Utf8 — Total, formally verified RFC 3629 UTF-8 decoder from raw `ByteArray`
  to Unicode code points (`Word = List Nat`), eliminating JSON parsing from the TCB.

  Proves (zero `sorry`, pure Lean 4 core):
    `decodeUtf8_utf8Len`: If `decodeUtf8 bytes = some w`, then `utf8Len w = bytes.size`.
  Thus every decoded code point's RFC 3629 byte count sums identically to the raw
  on-disk source file byte length.
-/
import SixBitLean.Spec

namespace SixBitLean.Utf8

/-- Total structural-fuel UTF-8 decoder operating directly on a raw `ByteArray`.
    Validates RFC 3629 continuation bytes, rejects overlong encodings and UTF-16 surrogates,
    and rejects code points > 0x10FFFF. -/
def decodeLoop (buf : ByteArray) (pos : Nat) : Nat → Option Word
  | 0 => if pos == buf.size then some [] else none
  | fuel + 1 =>
    if pos == buf.size then some []
    else if h0 : pos < buf.size then
      let b0 := (buf[pos]'h0).toNat
      if b0 < 0x80 then
        match decodeLoop buf (pos + 1) fuel with
        | some rest => some (b0 :: rest)
        | none => none
      else if 0xC2 ≤ b0 && b0 ≤ 0xDF then
        if h1 : pos + 1 < buf.size then
          let b1 := (buf[pos + 1]'h1).toNat
          if 0x80 ≤ b1 && b1 ≤ 0xBF then
            let cp := (b0 - 0xC0) * 64 + (b1 - 0x80)
            match decodeLoop buf (pos + 2) fuel with
            | some rest => some (cp :: rest)
            | none => none
          else none
        else none
      else if 0xE0 ≤ b0 && b0 ≤ 0xEF then
        if h2 : pos + 2 < buf.size then
          let b1 := (buf[pos + 1]'(by omega)).toNat
          let b2 := (buf[pos + 2]'h2).toNat
          if 0x80 ≤ b1 && b1 ≤ 0xBF && 0x80 ≤ b2 && b2 ≤ 0xBF then
            let cp := (b0 - 0xE0) * 4096 + (b1 - 0x80) * 64 + (b2 - 0x80)
            if 0x800 ≤ cp && !(0xD800 ≤ cp && cp ≤ 0xDFFF) then
              match decodeLoop buf (pos + 3) fuel with
              | some rest => some (cp :: rest)
              | none => none
            else none
          else none
        else none
      else if 0xF0 ≤ b0 && b0 ≤ 0xF4 then
        if h3 : pos + 3 < buf.size then
          let b1 := (buf[pos + 1]'(by omega)).toNat
          let b2 := (buf[pos + 2]'(by omega)).toNat
          let b3 := (buf[pos + 3]'h3).toNat
          if 0x80 ≤ b1 && b1 ≤ 0xBF && 0x80 ≤ b2 && b2 ≤ 0xBF && 0x80 ≤ b3 && b3 ≤ 0xBF then
            let cp := (b0 - 0xF0) * 262144 + (b1 - 0x80) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80)
            if 0x10000 ≤ cp && cp ≤ 0x10FFFF then
              match decodeLoop buf (pos + 4) fuel with
              | some rest => some (cp :: rest)
              | none => none
            else none
          else none
        else none
      else none
    else none

/-- Total RFC 3629 UTF-8 decoder from raw file bytes. -/
def decodeUtf8 (buf : ByteArray) : Option Word :=
  decodeLoop buf 0 buf.size

theorem utf8Len_cons (c : Nat) (rest : Word) :
    utf8Len (c :: rest) = utf8CharBytes c + utf8Len rest := by
  unfold utf8Len
  suffices ∀ (acc : Nat), (c :: rest).foldl (fun a cp => a + utf8CharBytes cp) acc =
      acc + utf8CharBytes c + rest.foldl (fun a cp => a + utf8CharBytes cp) 0 by
    simpa using this 0
  intro acc
  simp only [List.foldl_cons]
  have hshift : ∀ (L : Word) (init : Nat),
      L.foldl (fun a cp => a + utf8CharBytes cp) init =
      init + L.foldl (fun a cp => a + utf8CharBytes cp) 0 := by
    intro L
    induction L with
    | nil => intro init; simp
    | cons x xs ih =>
      intro init
      simp only [List.foldl_cons, Nat.zero_add]
      rw [ih (init + utf8CharBytes x), ih (utf8CharBytes x)]
      omega
  exact hshift rest (acc + utf8CharBytes c)

theorem decodeLoop_utf8Len (buf : ByteArray) (fuel pos : Nat) (w : Word)
    (h : decodeLoop buf pos fuel = some w) :
    pos ≤ buf.size ∧ utf8Len w = buf.size - pos := by
  induction fuel generalizing pos w with
  | zero =>
    unfold decodeLoop at h
    split at h
    · next heq =>
      simp only [beq_iff_eq] at heq
      simp only [Option.some.injEq] at h
      subst h; subst heq
      simp [utf8Len]
    · contradiction
  | succ f ih =>
    unfold decodeLoop at h
    split at h
    · next heq =>
      simp only [beq_iff_eq] at heq
      simp only [Option.some.injEq] at h
      subst h; subst heq
      simp [utf8Len]
    · split at h
      · next h0 =>
        dsimp only at h
        split at h
        · next hb1 =>
          cases hrec : decodeLoop buf (pos + 1) f with
          | none => rw [hrec] at h; contradiction
          | some rest =>
            rw [hrec] at h; simp only [Option.some.injEq] at h; subst h
            obtain ⟨hle, hlen⟩ := ih (pos + 1) rest hrec
            have hcb : utf8CharBytes (buf[pos]'h0).toNat = 1 := by
              unfold utf8CharBytes; simp [hb1]
            rw [utf8Len_cons, hcb, hlen]; omega
        · split at h
          · next hb2 =>
            split at h
            · next h1 =>
              split at h
              · next hc1 =>
                cases hrec : decodeLoop buf (pos + 2) f with
                | none => rw [hrec] at h; contradiction
                | some rest =>
                  rw [hrec] at h; simp only [Option.some.injEq] at h; subst h
                  obtain ⟨hle, hlen⟩ := ih (pos + 2) rest hrec
                  simp only [Bool.and_eq_true, decide_eq_true_eq] at hb2 hc1
                  have hcb : utf8CharBytes (((buf[pos]'h0).toNat - 0xC0) * 64 + ((buf[pos + 1]'h1).toNat - 0x80)) = 2 := by
                    unfold utf8CharBytes
                    split
                    · omega
                    · split
                      · rfl
                      · omega
                  rw [utf8Len_cons, hcb, hlen]; omega
              · contradiction
            · contradiction
          · split at h
            · next hb3 =>
              split at h
              · next h2 =>
                split at h
                · next hc2 =>
                  split at h
                  · next hrange3 =>
                    cases hrec : decodeLoop buf (pos + 3) f with
                    | none => rw [hrec] at h; cases h
                    | some rest =>
                      rw [hrec] at h; simp only [Option.some.injEq] at h; subst h
                      obtain ⟨hle, hlen⟩ := ih (pos + 3) rest hrec
                      simp only [Bool.and_eq_true, decide_eq_true_eq] at hb3 hc2 hrange3
                      have hcb : utf8CharBytes (((buf[pos]'h0).toNat - 0xE0) * 4096 + ((buf[pos + 1]'(by omega)).toNat - 0x80) * 64 + ((buf[pos + 2]'h2).toNat - 0x80)) = 3 := by
                        unfold utf8CharBytes
                        split
                        · omega
                        · split
                          · omega
                          · split
                            · rfl
                            · omega
                      rw [utf8Len_cons, hcb, hlen]; omega
                  · cases h
                · cases h
              · cases h
            · split at h
              · next hb4 =>
                split at h
                · next h3 =>
                  split at h
                  · next hc3 =>
                    split at h
                    · next hrange4 =>
                      cases hrec : decodeLoop buf (pos + 4) f with
                      | none => rw [hrec] at h; cases h
                      | some rest =>
                        rw [hrec] at h; simp only [Option.some.injEq] at h; subst h
                        obtain ⟨hle, hlen⟩ := ih (pos + 4) rest hrec
                        simp only [Bool.and_eq_true, decide_eq_true_eq] at hb4 hc3 hrange4
                        have hcb : utf8CharBytes (((buf[pos]'h0).toNat - 0xF0) * 262144 + ((buf[pos + 1]'(by omega)).toNat - 0x80) * 4096 + ((buf[pos + 2]'(by omega)).toNat - 0x80) * 64 + ((buf[pos + 3]'h3).toNat - 0x80)) = 4 := by
                          unfold utf8CharBytes
                          split
                          · omega
                          · split
                            · omega
                            · split
                              · omega
                              · rfl
                        rw [utf8Len_cons, hcb, hlen]; omega
                    · cases h
                  · cases h
                · cases h
              · cases h
      · cases h

/-- **Raw-File UTF-8 Fidelity Theorem**:
    Every raw byte buffer accepted by `decodeUtf8` decodes to a valid Unicode scalar
    sequence whose `utf8Len` equals the exact on-disk byte count `buf.size`. -/
theorem decodeUtf8_utf8Len (buf : ByteArray) (w : Word) (h : decodeUtf8 buf = some w) :
    utf8Len w = buf.size := by
  have := (decodeLoop_utf8Len buf buf.size 0 w h).2
  simpa using this

-- ============================================================================
-- RFC 3629 UTF-8 Round-Trip Fidelity & Decoder Injectivity
-- ============================================================================

/-- Exact RFC 3629 UTF-8 encoder for a single Unicode scalar value (as byte values `0..255`). -/
def encodeCharUtf8 (cp : Nat) : List Nat :=
  if cp < 0x80 then [cp]
  else if cp < 0x800 then [0xC0 + cp / 64, 0x80 + cp % 64]
  else if cp < 0x10000 then [0xE0 + cp / 4096, 0x80 + (cp / 64) % 64, 0x80 + cp % 64]
  else [0xF0 + cp / 262144, 0x80 + (cp / 4096) % 64, 0x80 + (cp / 64) % 64, 0x80 + cp % 64]

/-- Exact RFC 3629 UTF-8 encoder for a `Word`. -/
def encodeUtf8 (w : Word) : List Nat :=
  (w.map encodeCharUtf8).flatten

/-- Extract `len` consecutive raw bytes starting at `pos` from `buf`. -/
def rawBytesSlice (buf : ByteArray) (pos : Nat) : Nat → List Nat
  | 0 => []
  | n + 1 =>
    (if h : pos < buf.size then (buf[pos]'h).toNat else 0) :: rawBytesSlice buf (pos + 1) n

/-- Raw byte sequence of `buf`. -/
def rawBytes (buf : ByteArray) : List Nat :=
  rawBytesSlice buf 0 buf.size

theorem encodeCharUtf8_1 (b0 : Nat) (h0 : b0 < 0x80) :
    encodeCharUtf8 b0 = [b0] := by
  unfold encodeCharUtf8; simp [h0]

theorem encodeCharUtf8_2 (b0 b1 : Nat) (h0l : 0xC2 ≤ b0) (h0u : b0 ≤ 0xDF)
    (h1l : 0x80 ≤ b1) (h1u : b1 ≤ 0xBF) :
    encodeCharUtf8 ((b0 - 0xC0) * 64 + (b1 - 0x80)) = [b0, b1] := by
  unfold encodeCharUtf8
  have hge : ¬ ((b0 - 0xC0) * 64 + (b1 - 0x80) < 0x80) := by omega
  have hlt : (b0 - 0xC0) * 64 + (b1 - 0x80) < 0x800 := by omega
  simp only [hge, hlt, ↓reduceIte]
  have e0 : 0xC0 + ((b0 - 0xC0) * 64 + (b1 - 0x80)) / 64 = b0 := by omega
  have e1 : 0x80 + ((b0 - 0xC0) * 64 + (b1 - 0x80)) % 64 = b1 := by omega
  rw [e0, e1]

theorem encodeCharUtf8_3 (b0 b1 b2 : Nat) (h0l : 0xE0 ≤ b0) (h0u : b0 ≤ 0xEF)
    (h1l : 0x80 ≤ b1) (h1u : b1 ≤ 0xBF) (h2l : 0x80 ≤ b2) (h2u : b2 ≤ 0xBF)
    (hmin : 0x800 ≤ (b0 - 0xE0) * 4096 + (b1 - 0x80) * 64 + (b2 - 0x80)) :
    encodeCharUtf8 ((b0 - 0xE0) * 4096 + (b1 - 0x80) * 64 + (b2 - 0x80)) = [b0, b1, b2] := by
  unfold encodeCharUtf8
  have h1 : ¬ ((b0 - 0xE0) * 4096 + (b1 - 0x80) * 64 + (b2 - 0x80) < 0x80) := by omega
  have h2 : ¬ ((b0 - 0xE0) * 4096 + (b1 - 0x80) * 64 + (b2 - 0x80) < 0x800) := by omega
  have h3 : (b0 - 0xE0) * 4096 + (b1 - 0x80) * 64 + (b2 - 0x80) < 0x10000 := by omega
  simp only [h1, h2, h3, ↓reduceIte]
  have e0 : 0xE0 + ((b0 - 0xE0) * 4096 + (b1 - 0x80) * 64 + (b2 - 0x80)) / 4096 = b0 := by omega
  have e1 : 0x80 + ((b0 - 0xE0) * 4096 + (b1 - 0x80) * 64 + (b2 - 0x80)) / 64 % 64 = b1 := by omega
  have e2 : 0x80 + ((b0 - 0xE0) * 4096 + (b1 - 0x80) * 64 + (b2 - 0x80)) % 64 = b2 := by omega
  rw [e0, e1, e2]

theorem encodeCharUtf8_4 (b0 b1 b2 b3 : Nat) (h0l : 0xF0 ≤ b0) (h0u : b0 ≤ 0xF4)
    (h1l : 0x80 ≤ b1) (h1u : b1 ≤ 0xBF) (h2l : 0x80 ≤ b2) (h2u : b2 ≤ 0xBF)
    (h3l : 0x80 ≤ b3) (h3u : b3 ≤ 0xBF)
    (hmin : 0x10000 ≤ (b0 - 0xF0) * 262144 + (b1 - 0x80) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80)) :
    encodeCharUtf8 ((b0 - 0xF0) * 262144 + (b1 - 0x80) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80)) = [b0, b1, b2, b3] := by
  unfold encodeCharUtf8
  have h1 : ¬ ((b0 - 0xF0) * 262144 + (b1 - 0x80) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80) < 0x80) := by omega
  have h2 : ¬ ((b0 - 0xF0) * 262144 + (b1 - 0x80) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80) < 0x800) := by omega
  have h3 : ¬ ((b0 - 0xF0) * 262144 + (b1 - 0x80) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80) < 0x10000) := by omega
  simp only [h1, h2, h3, ↓reduceIte]
  have e0 : 0xF0 + ((b0 - 0xF0) * 262144 + (b1 - 0x80) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80)) / 262144 = b0 := by omega
  have e1 : 0x80 + ((b0 - 0xF0) * 262144 + (b1 - 0x80) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80)) / 4096 % 64 = b1 := by omega
  have e2 : 0x80 + ((b0 - 0xF0) * 262144 + (b1 - 0x80) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80)) / 64 % 64 = b2 := by omega
  have e3 : 0x80 + ((b0 - 0xF0) * 262144 + (b1 - 0x80) * 4096 + (b2 - 0x80) * 64 + (b3 - 0x80)) % 64 = b3 := by omega
  rw [e0, e1, e2, e3]

theorem decodeLoop_roundtrip (buf : ByteArray) (fuel pos : Nat) (w : Word)
    (h : decodeLoop buf pos fuel = some w) :
    encodeUtf8 w = rawBytesSlice buf pos (buf.size - pos) := by
  induction fuel generalizing pos w with
  | zero =>
    unfold decodeLoop at h
    split at h
    · next heq =>
      simp only [beq_iff_eq] at heq
      simp only [Option.some.injEq] at h; subst h
      have hsub : buf.size - pos = 0 := by omega
      rw [hsub]; rfl
    · cases h
  | succ f ih =>
    unfold decodeLoop at h
    split at h
    · next heq =>
      simp only [beq_iff_eq] at heq
      simp only [Option.some.injEq] at h; subst h
      have hsub : buf.size - pos = 0 := by omega
      rw [hsub]; rfl
    · split at h
      · next h0 =>
        dsimp only at h
        split at h
        · next hb1 =>
          cases hrec : decodeLoop buf (pos + 1) f with
          | none => rw [hrec] at h; cases h
          | some rest =>
            rw [hrec] at h; simp only [Option.some.injEq] at h; subst h
            have hih := ih (pos + 1) rest hrec
            have hsub : buf.size - pos = (buf.size - (pos + 1)) + 1 := by omega
            rw [hsub, rawBytesSlice, dif_pos h0]
            simp only [encodeUtf8, List.map_cons, List.flatten_cons, encodeCharUtf8_1 _ hb1,
                       List.cons_append, List.nil_append]
            exact congrArg _ hih
        · split at h
          · next hb2 =>
            split at h
            · next h1 =>
              split at h
              · next hc1 =>
                cases hrec : decodeLoop buf (pos + 2) f with
                | none => rw [hrec] at h; cases h
                | some rest =>
                  rw [hrec] at h; simp only [Option.some.injEq] at h; subst h
                  have hih := ih (pos + 2) rest hrec
                  simp only [Bool.and_eq_true, decide_eq_true_eq] at hb2 hc1
                  have hsub1 : buf.size - pos = (buf.size - (pos + 2)) + 2 := by omega
                  rw [hsub1, rawBytesSlice, dif_pos h0, rawBytesSlice, dif_pos h1]
                  simp only [encodeUtf8, List.map_cons, List.flatten_cons,
                             encodeCharUtf8_2 _ _ hb2.1 hb2.2 hc1.1 hc1.2,
                             List.cons_append, List.nil_append]
                  have heq2 : pos + 1 + 1 = pos + 2 := by omega
                  rw [heq2]; exact congrArg _ (congrArg _ hih)
              · cases h
            · cases h
          · split at h
            · next hb3 =>
              split at h
              · next h2 =>
                split at h
                · next hc2 =>
                  split at h
                  · next hrange3 =>
                    cases hrec : decodeLoop buf (pos + 3) f with
                    | none => rw [hrec] at h; cases h
                    | some rest =>
                      rw [hrec] at h; simp only [Option.some.injEq] at h; subst h
                      have hih := ih (pos + 3) rest hrec
                      simp only [Bool.and_eq_true, decide_eq_true_eq] at hb3 hc2 hrange3
                      have h1 : pos + 1 < buf.size := by omega
                      have hsub1 : buf.size - pos = (buf.size - (pos + 3)) + 3 := by omega
                      rw [hsub1, rawBytesSlice, dif_pos h0, rawBytesSlice, dif_pos h1,
                          rawBytesSlice, dif_pos (by omega : pos + 1 + 1 < buf.size)]
                      simp only [encodeUtf8, List.map_cons, List.flatten_cons,
                                 encodeCharUtf8_3 _ _ _ hb3.1 hb3.2 hc2.1.1.1 hc2.1.1.2 hc2.1.2 hc2.2 hrange3.1,
                                 List.cons_append, List.nil_append]
                      have heq2 : pos + 1 + 1 = pos + 2 := by omega
                      have heq3 : pos + 1 + 1 + 1 = pos + 3 := by omega
                      rw [heq3]; simp only [heq2]
                      exact congrArg _ (congrArg _ (congrArg _ hih))
                  · cases h
                · cases h
              · cases h
            · split at h
              · next hb4 =>
                split at h
                · next h3 =>
                  split at h
                  · next hc3 =>
                    split at h
                    · next hrange4 =>
                      cases hrec : decodeLoop buf (pos + 4) f with
                      | none => rw [hrec] at h; cases h
                      | some rest =>
                        rw [hrec] at h; simp only [Option.some.injEq] at h; subst h
                        have hih := ih (pos + 4) rest hrec
                        simp only [Bool.and_eq_true, decide_eq_true_eq] at hb4 hc3 hrange4
                        have h1 : pos + 1 < buf.size := by omega
                        have h2 : pos + 1 + 1 < buf.size := by omega
                        have h3' : pos + 1 + 1 + 1 < buf.size := by omega
                        have hsub1 : buf.size - pos = (buf.size - (pos + 4)) + 4 := by omega
                        rw [hsub1, rawBytesSlice, dif_pos h0, rawBytesSlice, dif_pos h1,
                            rawBytesSlice, dif_pos h2, rawBytesSlice, dif_pos h3']
                        simp only [encodeUtf8, List.map_cons, List.flatten_cons,
                                   encodeCharUtf8_4 _ _ _ _ hb4.1 hb4.2 hc3.1.1.1.1.1 hc3.1.1.1.1.2
                                     hc3.1.1.1.2 hc3.1.1.2 hc3.1.2 hc3.2 hrange4.1,
                                   List.cons_append, List.nil_append]
                        have heq2 : pos + 1 + 1 = pos + 2 := by omega
                        have heq3 : pos + 1 + 1 + 1 = pos + 3 := by omega
                        have heq4 : pos + 1 + 1 + 1 + 1 = pos + 4 := by omega
                        rw [heq4]; simp only [heq2, heq3]
                        exact congrArg _ (congrArg _ (congrArg _ (congrArg _ hih)))
                    · cases h
                  · cases h
                · cases h
              · cases h
      · cases h

/-- **RFC 3629 UTF-8 Round-Trip Theorem**:
    Re-encoding any decoded `Word` reproduces the exact raw on-disk byte sequence. -/
theorem encodeUtf8_decodeUtf8 (buf : ByteArray) (w : Word) (h : decodeUtf8 buf = some w) :
    encodeUtf8 w = rawBytes buf := by
  simpa [rawBytes] using decodeLoop_roundtrip buf buf.size 0 w h

/-- **UTF-8 Decoder Injectivity**:
    Two raw byte buffers decoding to the same `Word` are byte-for-byte identical. -/
theorem decodeUtf8_injective (b1 b2 : ByteArray) (w : Word)
    (h1 : decodeUtf8 b1 = some w) (h2 : decodeUtf8 b2 = some w) :
    rawBytes b1 = rawBytes b2 := by
  rw [← encodeUtf8_decodeUtf8 b1 w h1, encodeUtf8_decodeUtf8 b2 w h2]

#print axioms decodeUtf8_utf8Len
#print axioms encodeUtf8_decodeUtf8
#print axioms decodeUtf8_injective

end SixBitLean.Utf8
