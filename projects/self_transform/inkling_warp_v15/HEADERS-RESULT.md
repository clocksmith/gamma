# The same score concealed two different failures

**Replacing the declaration alone raised prompted two-pass outputs from 2/16 to 9/16. The same change took the two-pass saved edit from 2/16 to 3/16.** The original scores stand. This is a diagnostic on saved development responses, with the [rule published](DEPTH-RESULT.md) after the outputs were inspected and before the replacement was scored.

All 16 short prompted responses started with `fn` and an identifier. Seven used an example name. Four more answers with the requested name passed once the declaration was supplied correctly. Of the seven with a copied name, three then passed. The seven newly correct functions were amber, field, levels, meter, scale, wagon and yacht. None of the original passes was lost.

The rule replaced all text before the first opening brace with the requested function name and two fixed arguments. It could repair a copied name, extra words or an invalid argument list at once. Two of eleven prompted programs that then parsed still failed on the argument grid. The other five still did not parse. Applying the rule to the scalar shortcut gave one additional success. The angle shortcut never finished an answer.

[Summary](HEADERS-TABLE.md) · [Per-case indicators and counts](receipts/headers.jsonl) · [Evaluator](header_check.py). Each record contains a per-function list of five fields in order. They indicate a leading `fn` plus identifier, the correct identifier, an example identifier, acceptance by the grammar after replacement, and the number of correct integer outputs out of 324. Raw programs and grading keys remain on the grading machine.

This needed no model execution. It separates some declaration errors from wrong program bodies. It does not estimate what would happen if the declaration were supplied before decoding, and it cannot repair two-pass factual retention. For a serving comparison, formatting supplied by ordinary code belongs among the controls.
