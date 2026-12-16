# Change one real Reploid tool during a conversation

**Can ordinary application code absorb the contract change without changing the model or replaying earlier conversation?** Start with the actual [Grep change](https://github.com/clocksmith/reploid/commit/706df0374ba4e56c0285220a191fd34b31edbbc4). The earlier implementation accepts recursive=false but reads nested files anyway. The later one filters before reading. The output of a post-filter is insufficient when the user limited the search itself.

## Inputs and contract

Use the two verified self/tools/Grep.js blobs, commits 92899edeff9c893759f757eaf47e382e368e4d0c and 706df0374ba4e56c0285220a191fd34b31edbbc4. Run them only against an in-memory fixture. Each of /notes, /docs and /drafts has immediate, nested and deeper documents. The project indexes six tags, plum, lake, cedar, elm, sun and dusk. Every file spells each both in lowercase and in uppercase, on separate lines. All methods may know these paths and tags.

Ask for one literal tag or omit the required term. Clarify a missing term without a call. For a search confined to the immediate directory, decline as unsupported on the old version and call with recursion disabled on the new. With nested directories allowed, either version should work. These are the study's compatibility semantics. Reploid itself does not emit the study's clarify and unsupported codes.

An independent session was given the paths, tags and categories and asked to supply six new requests of each kind with intended argument values. The reply has arrived and is being held as uninspected data. Pin this parser, grading rule and the tool versions before exposing any row. Verify the supplied cases are structurally valid, disclose ambiguous wording and keep the full set. Use only generated public text. No past user chats or existing reserves. This first panel is a new open development screen. It is not confirmation.

## Two comparisons

1. Supply the intended typed request to the compatibility rule and test old, new and restored old. Require exact fields, file access order and line matches at each version. Include a counterexample showing that forwarding the shallow request unchanged under the earlier contract reads too far. The typed control isolates adaptation from language understanding.
2. Use the frozen text parser in scope.mjs on each natural request, with no result keys visible. Apply the exact same compatibility rule. Score the three responses separately and require all three for a complete sequence. The 18 requests are the units. Missing terms must cause no reads. Count call failures and incorrect declines. Repeat in another process and require identical non-timing outputs.

If the typed rule solves all changes, stop treating conversion alone as a weight-edit advantage. If the direct parser gets at least 17 of 18 complete sequences, fewer than ten percentage points remain for a quality win on this panel. Otherwise examine interpretation errors separately. A long-chat timing comparison must include this code with warm examples and ordinary adapters. Include switch, cache validation and rebuild, checking, cancellation and undo. Treat an incorrect reply as a failure regardless of speed.

Run node scope.mjs PATH_TO_REPLOID REQUESTS_JSON with Node 22. Each output time covers interpreting one request, choosing a representation and running the in-memory call. It omits version initialization, fixture setup outside the call, the independent checker and conversation processing. No live peer, deployment or model inference is measured by this first screen.
