/-
  SixBitLean.WitnessParser — Linear-time ByteArray parser for `.sbw` witness files.
  Produces a `WitnessCert` directly passed to the formally verified `verifyCert`.
  The witness file is completely untrusted: any malformed or forged witness is
  either rejected here or rejected by `verifyCert`.
-/
import SixBitLean.VerifyCore
import SixBitLean.VerifyYes

namespace SixBitLean.WitnessParser

structure Cursor where
  buf : ByteArray
  pos : Nat

@[inline] def Cursor.eof (c : Cursor) : Bool := c.pos ≥ c.buf.size
@[inline] def Cursor.peek (c : Cursor) : UInt8 := if h : c.pos < c.buf.size then c.buf[c.pos] else 0
@[inline] def Cursor.next (c : Cursor) : Cursor := { c with pos := c.pos + 1 }

partial def skipWS (c : Cursor) : Cursor :=
  if c.eof then c
  else
    let b := c.peek
    if b == 32 || b == 9 || b == 10 || b == 13 then skipWS c.next else c

partial def readNatLoop (c : Cursor) (acc : Nat) : Nat × Cursor :=
  if c.eof then (acc, c)
  else
    let b := c.peek
    if 48 ≤ b && b ≤ 57 then
      readNatLoop c.next (acc * 10 + (b.toNat - 48))
    else (acc, c)

def readNat (c : Cursor) : Except String (Nat × Cursor) := do
  let c := skipWS c
  if c.eof then throw "unexpected EOF reading Nat"
  let b := c.peek
  if !(48 ≤ b && b ≤ 57) then throw s!"expected digit at offset {c.pos}, got byte {b}"
  pure (readNatLoop c 0)

def readBool (c : Cursor) : Except String (Bool × Cursor) := do
  let (n, c1) ← readNat c
  if n == 0 then pure (false, c1)
  else if n == 1 then pure (true, c1)
  else throw s!"expected 0 or 1 for Bool, got {n}"

def readNatList (c : Cursor) : Except String (List Nat × Cursor) := do
  let (len, c) ← readNat c
  let mut acc : Array Nat := Array.mkEmpty len
  let mut cur := c
  for _ in [:len] do
    let (v, c') ← readNat cur
    acc := acc.push v
    cur := c'
  pure (acc.toList, cur)

def readBoolList (c : Cursor) : Except String (List Bool × Cursor) := do
  let (len, c) ← readNat c
  let mut acc : Array Bool := Array.mkEmpty len
  let mut cur := c
  for _ in [:len] do
    let (v, c') ← readBool cur
    acc := acc.push v
    cur := c'
  pure (acc.toList, cur)

def readMatrix (c : Cursor) : Except String (List (List Nat) × Cursor) := do
  let (rows, c) ← readNat c
  let mut acc : Array (List Nat) := Array.mkEmpty rows
  let mut cur := c
  for _ in [:rows] do
    let (r, c') ← readNatList cur
    acc := acc.push r
    cur := c'
  pure (acc.toList, cur)

def readBlockLoc (c : Cursor) : Except String (BlockLoc × Cursor) := do
  let (pidx, c) ← readNat c
  let (start, c) ← readNat c
  let (stop, c) ← readNat c
  pure ({ pidx, start, stop }, c)

def readBlockLocList (c : Cursor) : Except String (List BlockLoc × Cursor) := do
  let (n, c) ← readNat c
  let mut acc : Array BlockLoc := Array.mkEmpty n
  let mut cur := c
  for _ in [:n] do
    let (loc, c') ← readBlockLoc cur
    acc := acc.push loc
    cur := c'
  pure (acc.toList, cur)

def readCoverMap (c : Cursor) : Except String (CoverMap × Cursor) := do
  let (i, c) ← readNat c
  let (j, c) ← readNat c
  let (childIdx, c) ← readNat c
  let (lam, c) ← readNat c
  let (coords, c) ← readNatList c
  pure ({ i, j, childIdx, lam, coords }, c)

def readCoverMapList (c : Cursor) : Except String (List CoverMap × Cursor) := do
  let (n, c) ← readNat c
  let mut acc : Array CoverMap := Array.mkEmpty n
  let mut cur := c
  for _ in [:n] do
    let (cm, c') ← readCoverMap cur
    acc := acc.push cm
    cur := c'
  pure (acc.toList, cur)

def readPackingOcc (c : Cursor) : Except String (PackingOcc × Cursor) := do
  let (loc, c) ← readBlockLoc c
  let (pos, c) ← readNat c
  let (ms, c) ← readNatList c
  pure ({ loc, pos, maxShared := ms }, c)

partial def readPeelNode (c : Cursor) : Except String (PeelNode × Cursor) := do
  let (tag, c) ← readNat c
  if tag == 0 then
    let (n, c) ← readNat c
    let mut acc : Array PackingOcc := Array.mkEmpty n
    let mut cur := c
    for _ in [:n] do
      let (occ, c') ← readPackingOcc cur
      acc := acc.push occ
      cur := c'
    pure (PeelNode.dualLeaf acc.toList, cur)
  else if tag == 2 then
    let (denom, c) ← readNat c
    let (n, c) ← readNat c
    let mut acc : Array (PackingOcc × Nat) := Array.mkEmpty n
    let mut cur := c
    for _ in [:n] do
      let (occ, c') ← readPackingOcc cur
      let (wt, c') ← readNat c'
      acc := acc.push (occ, wt)
      cur := c'
    pure (PeelNode.fracDualLeaf denom acc.toList, cur)
  else if tag == 1 then
    let (loc, c) ← readBlockLoc c
    let (pos, c) ← readNat c
    let (ms, c) ← readNatList c
    let (nch, c) ← readNat c
    let mut chs : Array (List Nat × List Nat × PeelNode) := Array.mkEmpty nch
    let mut cur := c
    for _ in [:nch] do
      let (nb, c') ← readNatList cur
      let (na, c') ← readNatList c'
      let (ch, c') ← readPeelNode c'
      chs := chs.push (nb, na, ch)
      cur := c'
    let (cms, c1) ← readCoverMapList cur
    let (hasOut, c2) ← readNat c1
    if hasOut == 0 then
      pure (PeelNode.peelBranch loc pos ms chs.toList cms none, c2)
    else if hasOut == 1 then
      let (oc, c3) ← readPeelNode c2
      pure (PeelNode.peelBranch loc pos ms chs.toList cms (some oc), c3)
    else
      throw s!"invalid hasOut flag {hasOut}"
  else
    throw s!"unknown PeelNode tag {tag}"

partial def readProofNode (c : Cursor) : Except String (ProofNode × Cursor) := do
  let (tag, c) ← readNat c
  if tag == 0 then
    pure (ProofNode.rankLeaf, c)
  else if tag == 1 then
    let (loc, c) ← readBlockLoc c
    let (reach, c) ← readBoolList c
    let (ms, c) ← readNatList c
    let (annih, c) ← readNatList c
    pure (ProofNode.stuckLeaf loc reach ms annih, c)
  else if tag == 2 then
    let (loc, c) ← readBlockLoc c
    let (reach, c) ← readBoolList c
    let (ms, c) ← readNatList c
    let (nch, c) ← readNat c
    let mut chs : Array (List Nat × List Nat × ProofNode) := Array.mkEmpty nch
    let mut cur := c
    for _ in [:nch] do
      let (nb, c') ← readNatList cur
      let (na, c') ← readNatList c'
      let (ch, c') ← readProofNode c'
      chs := chs.push (nb, na, ch)
      cur := c'
    let (cms, c1) ← readCoverMapList cur
    pure (ProofNode.branchNode loc reach ms chs.toList cms, c1)
  else if tag == 3 then
    let (sOut, c) ← readNatList c
    let (sOutAnn, c) ← readMatrix c
    let (fPerp, c) ← readMatrix c
    let (alphaIn, c) ← readNatList c
    let (rankBlocksIn, c) ← readBlockLocList c
    let (rankDualsIn, c) ← readMatrix c
    let (kernelIn, c) ← readMatrix c
    let (peelRoot, c) ← readPeelNode c
    pure (ProofNode.peelNode sOut sOutAnn fPerp alphaIn rankBlocksIn rankDualsIn kernelIn peelRoot, c)
  else
    throw s!"unknown ProofNode tag {tag}"

def readWitnessBody (c : Cursor) : Except String (WitnessCert × Cursor) := do
  let (p, c) ← readNat c
  let (b, c) ← readNat c
  let (refutes, c) ← readNat c
  let (alpha, c) ← readNatList c
  let (rankBlocks, c) ← readBlockLocList c
  let (rankDuals, c) ← readMatrix c
  let (kernel, c) ← readMatrix c
  let (root, c) ← readProofNode c
  pure ({ p, b, refutes, alpha, rankBlocks, rankDuals, kernel, root }, c)

def parseWitness (buf : ByteArray) : Except String WitnessCert := do
  let c := skipWS ⟨buf, 0⟩
  let magic := "SBW1".toUTF8
  if c.pos + magic.size > buf.size then throw "truncated witness header"
  for i in [:magic.size] do
    if buf[c.pos + i]! != magic[i]! then throw "bad witness header (expected SBW1)"
  let c : Cursor := { buf, pos := c.pos + magic.size }
  let (cert, _) ← readWitnessBody c
  pure cert

def parseTopWitness (buf : ByteArray) : Except String TopCert := do
  let c := skipWS ⟨buf, 0⟩
  if c.pos + 4 > buf.size then throw "truncated witness header"
  let b0 := buf[c.pos]!
  let b1 := buf[c.pos + 1]!
  let b2 := buf[c.pos + 2]!
  let b3 := buf[c.pos + 3]!
  -- "SBW1" = single cert, "SBW2" = disjoint-alphabet split cert
  if b0 == 83 && b1 == 66 && b2 == 87 && b3 == 49 then
    let c : Cursor := { buf, pos := c.pos + 4 }
    let (cert, _) ← readWitnessBody c
    pure (TopCert.single cert)
  else if b0 == 83 && b1 == 66 && b2 == 87 && b3 == 50 then
    let c : Cursor := { buf, pos := c.pos + 4 }
    let (refutes, c) ← readNat c
    let (nComps, c) ← readNat c
    let mut acc : Array (List Nat × WitnessCert) := Array.mkEmpty nComps
    let mut cur := c
    for _ in [:nComps] do
      let (af, c1) ← readNatList cur
      let (cert, c2) ← readWitnessBody c1
      acc := acc.push (af, cert)
      cur := c2
    pure (TopCert.split refutes acc.toList)
  else
    throw "bad witness header (expected SBW1 or SBW2)"

def parseYesWitness (buf : ByteArray) : Except String YesWitness := do
  let c := skipWS ⟨buf, 0⟩
  if c.pos + 4 > buf.size then throw "truncated yes-witness header"
  let b0 := buf[c.pos]!
  let b1 := buf[c.pos + 1]!
  let b2 := buf[c.pos + 2]!
  let b3 := buf[c.pos + 3]!
  -- Expect header magic "SBY1"
  if !(b0 == 83 && b1 == 66 && b2 == 89 && b3 == 49) then
    throw "bad yes-witness header (expected SBY1)"
  let c : Cursor := { buf, pos := c.pos + 4 }
  let (nDict, c) ← readNat c
  let mut dictArr : Array Word := Array.mkEmpty nDict
  let mut locArr : Array (Nat × Nat × Nat × Nat) := Array.mkEmpty nDict
  let mut cur := c
  for _ in [:nDict] do
    let (w, c1) ← readNatList cur
    let (f1, c2) ← readNat c1
    let (o1, c3) ← readNat c2
    let (f2, c4) ← readNat c3
    let (o2, c5) ← readNat c4
    dictArr := dictArr.push w
    locArr := locArr.push (f1, o1, f2, o2)
    cur := c5
  let (nFiles, cFiles) ← readNat cur
  let mut parseArr : Array (List Nat) := Array.mkEmpty nFiles
  let mut cur2 := cFiles
  for _ in [:nFiles] do
    let (p, c') ← readNatList cur2
    parseArr := parseArr.push p
    cur2 := c'
  pure { dict := dictArr.toList, shareLocs := locArr.toList, parses := parseArr.toList }

end SixBitLean.WitnessParser
