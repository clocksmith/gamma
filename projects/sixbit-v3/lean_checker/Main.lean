/-
  sixbit-lean-check — Formally verified Shared Dictionary Capacity certificate checker.

  Two verification modes:
    1. Raw source-file mode (MINIMAL TCB — ZERO JSON parser in TCB!):
         sixbit-lean-check --raw <W2_cap160|W2_uncapped> <budget> <witness.sbw> <file1> <file2> ...
       Decodes each raw on-disk UTF-8 source file using the total, formally verified
       `SixBitLean.Utf8.decodeUtf8` (`decodeUtf8_utf8Len` proved in pure Lean 4 core).

    2. Question-JSON mode (for harness compatibility):
         sixbit-lean-check <question.json> <witness.sbw>

  Trust base (raw mode):
    1. SixBitLean.verifyCert_sound (zero sorry, axioms: [propext, Classical.choice, Quot.sound]).
    2. SixBitLean.Utf8.decodeUtf8_utf8Len (zero sorry, exact RFC 3629 UTF-8 byte fidelity).
    3. Main.lean (reads raw files, checks `cert.refutes >= budget && verifyCert progs cap cert`).
-/
import SixBitLean

open SixBitLean

def runVerify (progs : Corpus) (cap : Option Nat) (ruleName : String) (budget : Nat)
    (wPath : String) (mode : String) (t0 : Nat) : IO UInt32 := do
  let wBytes ← IO.FS.readBinFile wPath
  let tc ← match WitnessParser.parseTopWitness wBytes with
    | .ok c => pure c
    | .error msg =>
      IO.println s!"\{\"accepted\": false, \"mode\": \"{mode}\", \"error\": \"witness parse error: {msg}\"}"
      return 1
  let tParse ← IO.monoMsNow
  let budgetOk := tc.refutes ≥ budget
  let certOk := if budgetOk then verifyTopCert progs cap tc else false
  let tEnd ← IO.monoMsNow
  let accepted := budgetOk && certOk
  let lb := if accepted then tc.refutes + 1 else 0
  IO.println s!"\{\"accepted\": {accepted}, \"mode\": \"{mode}\", \"budget\": {budget}, \"refutes\": {tc.refutes}, \"lower_bound\": {lb}, \"rule\": \"{ruleName}\", \"programs\": {progs.length}, \"rank\": {tc.rankCount}, \"parse_ms\": {tParse - t0}, \"verify_ms\": {tEnd - tParse}, \"total_ms\": {tEnd - t0}}"
  return if accepted then 0 else 1

def runVerifyYes (progs : Corpus) (cap : Option Nat) (ruleName : String) (budget : Nat)
    (wPath : String) (mode : String) (t0 : Nat) : IO UInt32 := do
  let wBytes ← IO.FS.readBinFile wPath
  let wit ← match WitnessParser.parseYesWitness wBytes with
    | .ok w => pure w
    | .error msg =>
      IO.println s!"\{\"accepted\": false, \"mode\": \"{mode}\", \"error\": \"yes-witness parse error: {msg}\"}"
      return 1
  let tParse ← IO.monoMsNow
  let ok := verifyYes progs cap budget wit
  let tEnd ← IO.monoMsNow
  IO.println s!"\{\"accepted\": {ok}, \"mode\": \"{mode}\", \"answer\": \"yes\", \"budget\": {budget}, \"dict_len\": {wit.dict.length}, \"rule\": \"{ruleName}\", \"programs\": {progs.length}, \"parse_ms\": {tParse - t0}, \"verify_ms\": {tEnd - tParse}, \"total_ms\": {tEnd - t0}}"
  return if ok then 0 else 1

def readRawPrograms (filePaths : List String) : IO (Except String Corpus) := do
  let mut progsArr : Array Word := Array.mkEmpty filePaths.length
  for fp in filePaths do
    let raw ← IO.FS.readBinFile fp
    match Utf8.decodeUtf8 raw with
    | some w => progsArr := progsArr.push w
    | none => return .error s!"invalid RFC 3629 UTF-8 in {fp}"
  return .ok progsArr.toList

def parseRule (ruleStr : String) : Except String (Option Nat) :=
  match ruleStr with
  | "W2_cap160" => .ok (some 160)
  | "W2_uncapped" => .ok none
  | other => .error s!"unsupported rule '{other}'"

def main (args : List String) : IO UInt32 := do
  let t0 ← IO.monoMsNow
  match args with
  | "--raw" :: ruleStr :: budgetStr :: wPath :: filePaths =>
    if filePaths.isEmpty then
      IO.eprintln "Error: --raw mode requires at least one source file path"
      return 2
    let cap ← match parseRule ruleStr with
      | .ok c => pure c
      | .error e => IO.println s!"\{\"accepted\": false, \"error\": \"{e}\"}"; return 1
    let budget ← match budgetStr.toNat? with
      | some n => pure n
      | none => IO.println s!"\{\"accepted\": false, \"error\": \"invalid budget '{budgetStr}'\"}"; return 1
    match ← readRawPrograms filePaths with
    | .ok progs => runVerify progs cap ruleStr budget wPath "raw_utf8" t0
    | .error e => IO.println s!"\{\"accepted\": false, \"error\": \"{e}\"}"; return 1
  | "--yes-raw" :: ruleStr :: budgetStr :: wPath :: filePaths =>
    if filePaths.isEmpty then
      IO.eprintln "Error: --yes-raw mode requires at least one source file path"
      return 2
    let cap ← match parseRule ruleStr with
      | .ok c => pure c
      | .error e => IO.println s!"\{\"accepted\": false, \"error\": \"{e}\"}"; return 1
    let budget ← match budgetStr.toNat? with
      | some n => pure n
      | none => IO.println s!"\{\"accepted\": false, \"error\": \"invalid budget '{budgetStr}'\"}"; return 1
    match ← readRawPrograms filePaths with
    | .ok progs => runVerifyYes progs cap ruleStr budget wPath "yes_raw_utf8" t0
    | .error e => IO.println s!"\{\"accepted\": false, \"error\": \"{e}\"}"; return 1
  | [qPath, wPath] =>
    let qBytes ← IO.FS.readBinFile qPath
    let q ← match Json.parseQuestion qBytes with
      | .ok q => pure q
      | .error msg =>
        IO.println s!"\{\"accepted\": false, \"error\": \"question parse error: {msg}\"}"
        return 1
    runVerify q.programs q.cap q.ruleName q.budget wPath "question_json" t0
  | _ =>
    IO.eprintln "Usage:\n  sixbit-lean-check --raw <W2_cap160|W2_uncapped> <budget> <witness.sbw> <file1> [file2 ...]\n  sixbit-lean-check --yes-raw <W2_cap160|W2_uncapped> <budget> <witness.sby> <file1> [file2 ...]\n  sixbit-lean-check <question.json> <witness.sbw>"
    return 2
