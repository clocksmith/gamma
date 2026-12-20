# Conflicting records, short ledgers

Forty new questions in the format of [ekns/ceam-v12-benchmark](https://huggingface.co/datasets/ekns/ceam-v12-benchmark): 16 pairs that differ in one fact, and 8 with no answer. The author's ledgers hold 36 records, about 3,000 tokens. Ours hold 8, under 1,024, so the forty screen short ledgers only. Twelve repeat at 2,600 to 2,900 tokens to test searching. Our rules say whose records count; the author's do not (`--bare`).

    python3 make.py SEED SHORT.jsonl KEY.json --padded LONG.jsonl --tokenizer TOKENIZER.json
    python3 grade.py KEY.json ARM=SHORT_ANSWERS.jsonl,LONG_ANSWERS.jsonl ...

**Limit for simple rules: 15 of 40.** Blind guessing among five letters gets 8. It passes 15 with chance 0.0029, at most 0.047 over our 16 rules; a limit of 14 gives 0.127. Rules that ignore only authority get 14 by design, never both twins.
