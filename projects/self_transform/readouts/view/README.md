# Inspect an intervention

Open the [standalone evaluation](decisions.html) locally. Choose a consultation rule and an adoption rule to see which answers they changed. Each table cell opens its original requests with the rule, item, local answer, helper answer, reference judgment, priority within the round and call cost.

A skipped answer is visible to the evaluator only. The router had to choose before receiving any replies. A declined answer still incurred the call. The elapsed time sums the observed local path, the extra readout and the selected helper calls. It excludes setup, training, policy fitting and other costs listed separately in the [study protocol](../PLAN.doc.jsonl#decision-and-accounting).

From the readout directory, build a new standalone page from the public recordings with Python and NumPy. It sends no requests. The build checks the recorded choices, rankings, costs and complete outcomes. The optional browser test uses a local Playwright and Chromium installation.

```sh
work=$(mktemp -d)
python3 -B view/build.py "$work/decisions.html"
node view/test.cjs "$work/decisions.html"
```

Use `--teaching` to inspect the 144 in-sample requests instead. A separate reconstruction of the fits and decisions is described in [Replay](../REPLAY.doc.jsonl).
