/-
  SixBitLean.Json — Fast ByteArray-based RFC 8259 JSON parser for QUESTION.json.
  Decodes exact UTF-8 byte streams and \uXXXX (including UTF-16 surrogate pairs)
  into Unicode code points (`List Nat`), matching Python `ord(ch)` identically.
  Zero external dependencies.
-/
import SixBitLean.Spec

namespace SixBitLean.Json

inductive JVal where
  | null
  | bool (b : Bool)
  | nat (n : Nat)
  | str (cps : List Nat)
  | arr (items : List JVal)
  | obj (fields : List (String × JVal))
deriving Repr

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

def hexVal (b : UInt8) : Option Nat :=
  if 48 ≤ b && b ≤ 57 then some (b.toNat - 48)
  else if 65 ≤ b && b ≤ 70 then some (b.toNat - 55)
  else if 97 ≤ b && b ≤ 102 then some (b.toNat - 87)
  else none

def optToExcept {α : Type} (o : Option α) (msg : String) : Except String α :=
  match o with | some v => .ok v | none => .error msg

def parseHex4 (c : Cursor) : Except String (Nat × Cursor) := do
  if c.pos + 4 > c.buf.size then throw "truncated \\u escape"
  let d0 ← optToExcept (hexVal c.buf[c.pos]!) "bad hex"
  let d1 ← optToExcept (hexVal c.buf[c.pos + 1]!) "bad hex"
  let d2 ← optToExcept (hexVal c.buf[c.pos + 2]!) "bad hex"
  let d3 ← optToExcept (hexVal c.buf[c.pos + 3]!) "bad hex"
  pure (d0 * 4096 + d1 * 256 + d2 * 16 + d3, { c with pos := c.pos + 4 })

def decodeUtf8 (c : Cursor) : Except String (Nat × Cursor) := do
  if c.eof then throw "unexpected EOF in string"
  let b0 := c.peek.toNat
  if b0 < 0x80 then
    pure (b0, c.next)
  else if b0 < 0xC0 then
    throw "invalid UTF-8 lead byte"
  else if b0 < 0xE0 then
    if c.pos + 2 > c.buf.size then throw "truncated 2-byte UTF-8"
    let b1 := c.buf[c.pos + 1]!.toNat
    let cp := ((b0 &&& 0x1F) <<< 6) ||| (b1 &&& 0x3F)
    pure (cp, { c with pos := c.pos + 2 })
  else if b0 < 0xF0 then
    if c.pos + 3 > c.buf.size then throw "truncated 3-byte UTF-8"
    let b1 := c.buf[c.pos + 1]!.toNat
    let b2 := c.buf[c.pos + 2]!.toNat
    let cp := ((b0 &&& 0x0F) <<< 12) ||| ((b1 &&& 0x3F) <<< 6) ||| (b2 &&& 0x3F)
    pure (cp, { c with pos := c.pos + 3 })
  else
    if c.pos + 4 > c.buf.size then throw "truncated 4-byte UTF-8"
    let b1 := c.buf[c.pos + 1]!.toNat
    let b2 := c.buf[c.pos + 2]!.toNat
    let b3 := c.buf[c.pos + 3]!.toNat
    let cp := ((b0 &&& 0x07) <<< 18) ||| ((b1 &&& 0x3F) <<< 12) ||| ((b2 &&& 0x3F) <<< 6) ||| (b3 &&& 0x3F)
    pure (cp, { c with pos := c.pos + 4 })

partial def parseStringLoop (c : Cursor) (acc : Array Nat) : Except String (List Nat × Cursor) := do
  if c.eof then throw "unterminated string"
  let b := c.peek
  if b == 34 then -- '"'
    pure (acc.toList, c.next)
  else if b == 92 then -- '\\'
    let c1 := c.next
    if c1.eof then throw "unterminated escape"
    let e := c1.peek
    if e == 34 then parseStringLoop c1.next (acc.push 34)
    else if e == 92 then parseStringLoop c1.next (acc.push 92)
    else if e == 47 then parseStringLoop c1.next (acc.push 47)
    else if e == 98 then parseStringLoop c1.next (acc.push 8)
    else if e == 102 then parseStringLoop c1.next (acc.push 12)
    else if e == 110 then parseStringLoop c1.next (acc.push 10)
    else if e == 114 then parseStringLoop c1.next (acc.push 13)
    else if e == 116 then parseStringLoop c1.next (acc.push 9)
    else if e == 117 then -- 'u'
      let (u1, c2) ← parseHex4 c1.next
      if 0xD800 ≤ u1 && u1 ≤ 0xDBFF then
        -- Surrogate pair
        if c2.pos + 2 ≤ c2.buf.size && c2.buf[c2.pos]! == 92 && c2.buf[c2.pos + 1]! == 117 then
          let (u2, c3) ← parseHex4 { c2 with pos := c2.pos + 2 }
          if 0xDC00 ≤ u2 && u2 ≤ 0xDFFF then
            let cp := 0x10000 + ((u1 - 0xD800) <<< 10) + (u2 - 0xDC00)
            parseStringLoop c3 (acc.push cp)
          else
            parseStringLoop c2 (acc.push u1)
        else
          parseStringLoop c2 (acc.push u1)
      else
        parseStringLoop c2 (acc.push u1)
    else throw s!"unknown JSON escape byte {e}"
  else
    let (cp, c1) ← decodeUtf8 c
    parseStringLoop c1 (acc.push cp)

def parseString (c : Cursor) : Except String (List Nat × Cursor) := do
  let c := skipWS c
  if c.eof || c.peek != 34 then throw "expected '\"'"
  parseStringLoop c.next #[]

def cpsToString (cps : List Nat) : String :=
  String.ofList (cps.map Char.ofNat)

partial def skipDigits (c : Cursor) : Cursor :=
  if c.eof then c
  else
    let b := c.peek
    if (48 ≤ b && b ≤ 57) || b == 46 || b == 101 || b == 69 || b == 43 || b == 45 then
      skipDigits c.next
    else c

partial def parseNatLoop (c : Cursor) (acc : Nat) : Nat × Cursor :=
  if c.eof then (acc, c)
  else
    let b := c.peek
    if 48 ≤ b && b ≤ 57 then
      parseNatLoop c.next (acc * 10 + (b.toNat - 48))
    else (acc, c)

def parseNumber (c : Cursor) : Except String (JVal × Cursor) := do
  if c.peek == 45 then -- negative or float, skip cleanly as null for unused fields
    pure (.null, skipDigits c.next)
  else
    let (n, c1) := parseNatLoop c 0
    if !c1.eof && (c1.peek == 46 || c1.peek == 101 || c1.peek == 69) then
      pure (.null, skipDigits c1)
    else
      pure (.nat n, c1)

def expectBytes (c : Cursor) (s : String) : Except String Cursor := do
  let bs := s.toUTF8
  if c.pos + bs.size > c.buf.size then throw s!"expected '{s}'"
  for i in [:bs.size] do
    if c.buf[c.pos + i]! != bs[i]! then throw s!"expected '{s}'"
  pure { c with pos := c.pos + bs.size }

mutual
partial def parseVal (c : Cursor) : Except String (JVal × Cursor) := do
  let c := skipWS c
  if c.eof then throw "unexpected EOF in JSON"
  let b := c.peek
  if b == 34 then
    let (cps, c1) ← parseString c
    pure (.str cps, c1)
  else if b == 91 then -- '['
    parseArr c.next #[]
  else if b == 123 then -- '{'
    parseObj c.next #[]
  else if b == 116 then -- 't'
    let c1 ← expectBytes c "true"
    pure (.bool true, c1)
  else if b == 102 then -- 'f'
    let c1 ← expectBytes c "false"
    pure (.bool false, c1)
  else if b == 110 then -- 'n'
    let c1 ← expectBytes c "null"
    pure (.null, c1)
  else if b == 45 || (48 ≤ b && b ≤ 57) then
    parseNumber c
  else
    throw s!"unexpected JSON byte {b} at offset {c.pos}"

partial def parseArr (c : Cursor) (acc : Array JVal) : Except String (JVal × Cursor) := do
  let c := skipWS c
  if c.eof then throw "unterminated array"
  if c.peek == 93 then pure (.arr acc.toList, c.next) -- ']'
  else
    let (v, c1) ← parseVal c
    let c1 := skipWS c1
    if c1.eof then throw "unterminated array"
    if c1.peek == 44 then parseArr c1.next (acc.push v) -- ','
    else if c1.peek == 93 then pure (.arr (acc.push v).toList, c1.next)
    else throw s!"expected ',' or ']' at offset {c1.pos}"

partial def parseObj (c : Cursor) (acc : Array (String × JVal)) : Except String (JVal × Cursor) := do
  let c := skipWS c
  if c.eof then throw "unterminated object"
  if c.peek == 125 then pure (.obj acc.toList, c.next) -- '}'
  else
    let (kcps, c1) ← parseString c
    let c1 := skipWS c1
    if c1.eof || c1.peek != 58 then throw s!"expected ':' at offset {c1.pos}" -- ':'
    let (v, c2) ← parseVal c1.next
    let c2 := skipWS c2
    if c2.eof then throw "unterminated object"
    let acc' := acc.push (cpsToString kcps, v)
    if c2.peek == 44 then parseObj c2.next acc'
    else if c2.peek == 125 then pure (.obj acc'.toList, c2.next)
    else throw s!"expected ',' or '}}' at offset {c2.pos}"
end

def parse (buf : ByteArray) : Except String JVal := do
  let (v, _) ← parseVal ⟨buf, 0⟩
  pure v

structure Question where
  programs : Corpus
  cap : Option Nat
  ruleName : String
  budget : Nat

def JVal.lookup (v : JVal) (key : String) : Option JVal :=
  match v with
  | .obj fields => (fields.find? fun (k, _) => k == key).map Prod.snd
  | _ => none

def parseQuestion (buf : ByteArray) : Except String Question := do
  let j ← parse buf
  let progsVal ← match j.lookup "programs" with
    | some v => .ok v
    | none => .error "QUESTION.json missing 'programs'"
  let progs ← match progsVal with
    | .arr items =>
      items.mapM fun item => match item with
        | .str cps => .ok cps
        | _ => .error "program entry is not a string"
    | _ => .error "'programs' is not an array"
  let ruleStr ← match j.lookup "rule" with
    | some (.str cps) => .ok (cpsToString cps)
    | _ => .error "QUESTION.json missing string 'rule'"
  let cap ← match ruleStr with
    | "W2_cap160" => .ok (some 160)
    | "W2_uncapped" => .ok none
    | other => .error s!"unsupported rule '{other}'"
  let budget ← match j.lookup "budget" with
    | some (.nat n) => .ok n
    | _ => .error "QUESTION.json missing nat 'budget'"
  pure { programs := progs, cap := cap, ruleName := ruleStr, budget := budget }

end SixBitLean.Json
