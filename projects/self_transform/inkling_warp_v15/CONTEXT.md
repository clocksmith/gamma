# What happens to a conversation at a specialist switch?

**The checked Reploid and Doppler paths include the active adapter in two separate identity checks.** Clearing the session after a request does not by itself tell us whether a conversation has a retained context. Changing a normal adapter changes the eligibility of that context. These are observations about the pinned implementations. No measurements of deployed usage, integration changes or alterations to user sessions.

## Execution and retention

* [Reploid chat scheduling](https://github.com/clocksmith/reploid/blob/1da7c909aa6c11fffca3ef9458381d2af4895bb3/packages/reploid/src/chat/scheduler.js#L100-L124) installs the requested set and resets on exit, including abort. In the [scoped provider](https://github.com/clocksmith/reploid/blob/1da7c909aa6c11fffca3ef9458381d2af4895bb3/shared/infrastructure/scoped-model-provider.js#L140-L166), Doppler accepts at most one adapter. A governed adapter can stay resident on a matching publication. [Cleanup](https://github.com/clocksmith/reploid/blob/1da7c909aa6c11fffca3ef9458381d2af4895bb3/shared/infrastructure/scoped-model-provider.js#L359-L365) separately discards an incomplete context.
* For eligible sessions the [provider](https://github.com/clocksmith/reploid/blob/1da7c909aa6c11fffca3ef9458381d2af4895bb3/shared/infrastructure/scoped-model-provider.js#L308-L317) asks for a cached context using the owner, context ID, model identity **and adapter identities**. [Entry limits, eviction and cancellation](https://github.com/clocksmith/reploid/blob/1da7c909aa6c11fffca3ef9458381d2af4895bb3/shared/vendor/reploid/mesh/generation-context-cache.js#L19-L65) apply. Switching from A to B can hit an old B entry, consume space for both, or incur a miss. A large catalog does not imply many simultaneous adapters or many cached conversations.
* [Doppler](https://github.com/clocksmith/doppler/blob/d30bf4ae189ca256f5da8043f554337b4b9cfad6/src/inference/pipelines/text/generator/session/sequence-state.js#L371-L407) also checks runtime, plan and adapter digest internally. The [prefix rule](https://github.com/clocksmith/doppler/blob/d30bf4ae189ca256f5da8043f554337b4b9cfad6/src/inference/pipelines/text/generator/session/sequence-state.js#L424-L445) requires a strictly longer input and an exact complete match to the old tokens. Matching a shorter shared beginning cannot rewind the recurrent state. Equal inputs still require last-position logits.

## Implications for a test

Measure one resident model and a sequence of distinct skills within one owner's authorized conversation. Keep the token transcript fixed when checking state equality. Include repeated, alternating and cancelled requests. Compare an already cached specialist, a fully warmed prompt, delayed activation and a fresh recomputation using the exact same semantic contract. Report misses and time from submission through cleanup. Switching, loss of cached state and prompt processing can matter even when the per-token correction is cheap.

[Terminal readouts](TAPE.md) ask whether the same exact state suffices independently of the requested output program. A successful study would still need a separate, explicitly supported output operation. Retain program identity in execution evidence. Preserve owner isolation, history matching, cancellation, cache budgets and every input affecting stored state. Never remove a general adapter digest from either check. A conventional output-only implementation gets the same optimization. The CPU study does not demonstrate GPU support.

## Source SHA-256 at linked commits

| Path | Digest |
|---|---|
| scoped-model-provider.js | 311b49f3371952ef30d04cec548e7b88c602e21c8f360ccbab03b0b06c45b00c |
| generation-context-cache.js | d51bc4c037c73a3e9ac47fedcfbf783d73ed0222e2bc4bdbb8891a6ea0e980bd |
| scheduler.js | f8dedf3791f647176d094ce94ed6b3897204fdc23106e0cb7b73f8cac70f44be |
| sequence-state.js | c113ca5b100e5931081576aec4a2c705f7000eef13c383a0f04945fb911112b7 |
