# Measure factual answers that come after the intervention

The fifteen original retained answers all precede the change of expert sets. **Can a restricted decoder preserve complete correct replies when the second and third decisions depend on it?** This is an open CPU diagnostic for [expert placement](PARTITION.md). A single lost answer matters even if another answer improves. No specialist wins or new blind evaluation are possible here.

## Predeclared inputs

Build 48 ordinary three-part prompts on the grader. The first 16 use the original public fact list in triples with offsets 0, 5 and 10 modulo 16. Every question occupies each slot once. These triples are correlated. Another 32 contain addition, order and letter positions. Each block of eight has all eight truth vectors. There is no example in the input. Keep the requests and all answers fixed, including those the ordinary model misses. No prompts from a conversation or from a reserve enter the panel.

Use exactly three answers, YES or NO separated by whitespace. Ignore case and surrounding whitespace. Reject all other text, including an extra answer, and any sequence that does not end within 16 tokens. A malformed sequence receives no slot credit. The primary outcome is the exact **complete** triple. Report slot two and three jointly as a diagnostic. Record token IDs, score-vector digests, changed replies, gains and losses.

## Three programs by three ways to finish

For each of ordinary, fresh and timed, repeat unrestricted, half and six in that order. No code examples on factual questions. Use the same 12,360-byte and 15,944-byte corrections throughout each specialist request, including the prompt. Check all initial factual vectors against the program's own reference, the answers to the old facts and full bitwise recovery after each arm. Check identical initial answer score vectors and first emitted tokens across each set of three.

* Full uses eight experts out of every 128 in all 48 visits.
* Half uses all 128 for the prompt. Only while consuming generated inputs, it takes eight of the 64 available per physical layer. Select the same profile as [the transfer test](TRANSFER.md). If no single profile transfers, use the original uniform calibration from [the fresh program](RESIDENT-RESULT.md) for diagnosis only.
* Six uses the full bank for the prompt and six in each outer layer during the answer. Preserve the eight-way core. Use the same CPU implementation of the score, ties, expert arithmetic and normalization. The CPU still computes eight outputs before reducing six. These measurements do not time a narrow kernel.

Require zero lost triples relative to the corresponding full program to keep a general retention claim open for a restriction. Also require zero losses against ordinary full execution for joint preservation. A pass needs broader independent evidence. A loss rules out automatic substitution for these requests, even when the aggregate score ties. Retaining the old 15 individual answers remains a separate requirement. A new cache identity is always required. Compare actual outputs before claiming equivalence.

## Reproduction

Build triples.inputs and triples.targets in a clean folder by piping the tracked inkling_warp_v11/bithead/retain.json into python3 -B triples.py. Verify TRIPLES.sha256 and the transfer receipts. Send only triples.inputs with the worker, model dependencies and chosen mask to Jupiter. Under the pinned six-thread environment run python3 -Bu triple_run.py PROFILE_FILE PROFILE_SHA256 with events redirected to a new directory. One model, 52 GiB RSS, 55 minutes and 4 MiB scratch ceiling. Grade on Mars with python3 -B triple_report.py triple01. The generated factual answers are public diagnostic data.
