# See which decisions changed

**Keeping corrections helped on 40 later requests and hurt on 13.** Use the local comparison to see the two questions, the original text, both decisions, the owner's judgment and all 16 teachings for that job. The 84 entries are alternative readings of the same open study, including replays and one hindsight calculation. The [cost and coverage report](../RESULT.doc.jsonl) explains which runs can be compared.

Start from the version directory with Python 3.11 or newer and a new destination. Open the resulting HTML file locally. The file contains the fictional cases, feedback, scores and labels. It makes no network requests.

```sh
shasum -a 256 -c -s ledger/view/BUILD.sha256
python3 -B rebuild_open.py /new/open
python3 -B ledger/view/build.py ledger /new/open /new/compare.html
```

Expected SHA-256 for the standalone file is `df909a0ed931e0e612c7f65d875d18d2202b7b4309c19b31da5ce8142d77d375`. The build checks the four input digests, request order and totals for each entry.

With Playwright and Chromium available locally, run `node ledger/view/test.cjs /new/compare.html`. It checks 320, 390, 820 and 1,240 pixel layouts, the 84 selectors, 160 requests, the two decisions per request, the teaching lists and every difference between the initial two methods. The test rejects external requests and browser errors.
