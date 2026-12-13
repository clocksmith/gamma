# Order of evidence

1. Separate agents authored the prompts and label key, and wrote the
   scorer. The builder received the challenge schema and label rules.
   File digests are in sealed.sha256. The evaluator and author are agents,
   not independent laboratories. All requests are synthetic.
2. DEV.md concerns one separate smoke question. Protocol, fitting,
   assembly, kernel, device runner, scorer and challenge digests were
   frozen in [84a5657ff](https://github.com/clocksmith/gamma/commit/84a5657ff764d4c0b16e12a0daa5c9723224ba53).
   Only then were the messages and support labels staged.
3. The base features and plans are in [aab54a6d8](https://github.com/clocksmith/gamma/commit/aab54a6d84424ad23bb2b00d365230f71d611539).
   The single-input distance calculation was specified during base
   capture. It does not require evaluation labels.
4. After fitting, we observed little disagreement and added a secondary
   [question about the whole menu](MENU.md). All 432 candidate decisions
   were calculated outside the model. Two selected paths were also
   executed on the device. The label-free bound was pushed in
   [82637c04f](https://github.com/clocksmith/gamma/commit/82637c04fa75ecb756daa624bae33d42c69ae6dc).
   Neither observation changed the frozen primary analysis.
5. The [complete prediction receipt](https://github.com/clocksmith/gamma/commit/a58532057e9026dcb9a11b790880567395ab75f2)
   binds all eight arms and the external readout. The scorer agent checked
   both manifests and executed its unmodified scorer against the author's
   sealed key. The builder's replay was byte-identical. Score SHA-256
   `4f9a32d0597f3c0401226374e26e087a375f91552c02c35d499091452b523c9e`.
   No reserve or replacement cases. This stream is now closed.
