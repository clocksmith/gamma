# Additional deployment draw

This pool is separate from every sealed Self-Transform trial, including the two prior output-head studies. The new [native head](../phase_head/PLAN.md) must qualify on known data before any model sees any request here. The only exploration as of this specification counted records, users and eligible labels. It used no model outputs, input snippets or semantic choices. No manual examples.

Use [Xingkun Liu, Arash Eshghi, Pawel Swietojanski and Verena Rieser's home assistant data](https://github.com/xliuhw/NLU-Evaluation-Data/tree/f6071b496b17d71e6eb43f543af0707f4ff30557), [study](https://arxiv.org/abs/1901.10148), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The all-data CSV in AnnotatedData has SHA-256

    5f6dbf6d38fc111217924945ac59c554e0b926d5aa836ecdd0d089d2ca48e1d9

Use UTF-8 and the semicolon-delimited table. Retain normalized utterances of 1 to 240 characters with at least one letter or digit, status exactly the string null, no model control prefix and a nonblank user ID. For the entire source remove all nonunique utterances after NFKC case folding and stripping nonalphanumeric characters. Use the normalized answer field as supplied. The destination is assigned by the combination of scenario and intent. No scenarios, intent labels, contributor IDs or annotation columns enter a request.

For each user, interpret the entire SHA-256 of PT01-HOME-v1/ followed by the source user ID as an unsigned big-endian integer modulo ten. Digits 0 through 3 supply fitting data, 4 and 5 selection data, 6 through 9 the final evaluation. Include *all* 56 intents with at least 8, 4 and 16 eligible requests respectively. Assign the first 56 destination rows from the original panel to the intents in SHA-256 order. Order choices within each group by an independently labeled digest of their normalized utterance and zero-based data-row number. Take the first 8, 4 or 16, then permute the associated requests in each split by a third fixed digest. No replacement draw.

Record counts, digests and anonymous integer indices. Regenerate request and label text from the pinned public source on the evaluation host. No private speech, financial records or previous unseen data. This is a fresh assignment with disjoint contributors and different sources of text. It cannot exclude pretraining overlap or establish scoring on a held-out human study. The labels are those of this dataset. Parsing and display conventions are controlled by the study.

A separate scoring protocol will pin every algorithm, precision, hypothesis, failure condition and effect threshold. This file alone does not authorize model execution.
