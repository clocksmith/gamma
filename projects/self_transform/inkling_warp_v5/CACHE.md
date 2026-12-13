# Separate timing replay on the already locked demonstration prompts

The scoped Doppler session from dr.open exposes supports('generationContext').
The combined runner and dispatch probe checked a raw-handle property instead,
so both skipped caching. Preserve those logs. Replay only the original 12
prompted requests on the same unedited Q16 state, with the scoped API, in
original order. No answer key on the device. Require every response to
match the original generation exactly, identical input lengths and positive
reported reuse on every request after the first. Report preparation, the
first call and all remaining times separately. On failure publish diagnostics
only. Do not change quality scores, prompts, weights, guard or token cap.
