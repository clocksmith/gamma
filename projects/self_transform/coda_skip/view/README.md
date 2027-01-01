# Inspect the Coda decisions

Open [the offline comparison](selection.html) locally. Pick a round and wording, then a job. The five calls are selected from twenty requests. The blue line marks the highest possible priority before reading pass one. The dot gives the priority from a separate complete run. The dashed line marks the fifth-best score. A skipped read is safe only below that cutoff.

The detail view shows the rule and both questions about the same item. A skipped call shows no helper answer. The [recorded outcomes](../evidence/decisions.jsonl) include every alternative for grading. The two questions were separate model requests. Use [the result](../RESULT.doc.jsonl) to compare the policy with local alternatives and account for memory, training and elapsed time.

The page contains all 480 decisions and makes no network requests. The [cross-platform check](../PORTABILITY.doc.jsonl) rebuilds it from the public evidence and compares the bytes. To build a separate copy on the recording platform and run the optional interaction test with Playwright and Chromium installed, use these commands from here.

```sh
work=$(mktemp -d)
python3 -B build.py "$work/selection.html"
node test.cjs "$work/selection.html" "$work"
```
