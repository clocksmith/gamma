# Rebuild the field-choice screen

Work in this directory. Only the original, public-development [desk inputs](../inkling_warp_v15/DESKS.md) and the matching Inkling tokenizer are admissible. Supply the four-prompt retrieval file built by desks.py as DESKS and the original argument directory containing only the already-open exports as ARGUMENTS. The two scorer CLIs require Python 3.11+ and tokenizers. The contents of the GPU packet are recoverable user examples. Use private directories. Never transfer the grading exports.

Build the "alone" practice bundle from the [v17 instructions](../inkling_warp_v17/BUILD.md) as BASE. Check its transfer manifest before deriving a new executable. The assembly verifies the original full closure and replaces the experiment entry point. It uses the physical full-bank runtime and worker instrumentation from that bundle. No production installation is changed.

```sh
shasum -a 256 -c FREEZE.sha256
cmp "$BASE/transfer.sha256" ../inkling_warp_v17/practice/alone.sha256
python3 -B build.py "$BASE" "$DESKS" "$TOKENIZER" "$NEW/practice" --practice
python3 -B build.py "$BASE" "$DESKS" "$TOKENIZER" "$NEW/dev"
cmp "$NEW/practice/transfer.sha256" practice.sha256
cmp "$NEW/dev/transfer.sha256" dev.sha256
node test.mjs "$NEW/dev"
python3 -B -m unittest test_score test_second test_gates
```

On an authorized dedicated AMD research peer, use the original v17 guarded procedure. Check both levels of the manifest after unpacking, link the pinned runtime dependencies inside worker/doppler, set MODEL to the existing local model directory and supply the verified node worker PID of the protected serving process. The loader requires the original checkpoint manifest and tokenizer hashes. Run one worker at a time using the host and device leases and service guards. The guard has a 225-minute cap. Use distinct output labels matching desk followed by digits. Practice covers index zero, a validation question used only to test mechanics, with no reference supplied. The development worker supports disjoint half-open START and STOP ranges for capacity interruptions. Keep failed attempts separate. A completed range requires exit zero, health ok, before and after bank audits and every scheduled panel.

```sh
sha256sum -c transfer.sha256
(cd worker/doppler && sha256sum --quiet -c closure.sha256)
# Run from practice
START=0 STOP=1 node guard.mjs desk01 0 "$PEER_PID"
# Run from dev once the practice trace passes
START=0 STOP=64 node guard.mjs desk01 2 "$PEER_PID"
```

Transfer the original full trace privately to the grading host. Set EVENTS to events.jsonl (concatenate completed disjoint ranges in ascending order if necessary). Freeze the unlabeled referral lists first. Both scorer invocations read the grading reference only after all required branches in their input pass validation. No teacher receives any of these files.

```sh
python3 -B gates.py "$EVENTS" "$NEW/picks.json"
python3 -B score.py "$ARGUMENTS" "$TOKENIZER" "$DESKS" "$EVENTS" "$NEW/first.json"
python3 -B second.py "$ARGUMENTS" "$TOKENIZER" "$DESKS" "$EVENTS" "$NEW/next.json"
python3 -B gates.py "$EVENTS" "$NEW/picks.json" "$NEW/first.json" "$NEW/next.json" "$NEW/ceilings.json"
```

Exhaustive replay includes full row readbacks and forced generation. The clock for this screen cannot be interpreted as product serving latency.
