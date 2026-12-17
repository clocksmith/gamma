# Reploid skill switch replay

Open **skills.html** locally. Choose a request pair and turn either skill on or off. The answer, search plan and score come from the recorded GPU run. The pass diagram shows when each skill ran. These controls replay known answers. No network request, live inference, chat update, filesystem search or deployment occurs.

- **write.bin** and **middle.bin** are the two measured files for the separate-pass condition. The other four files implement comparison schedules derived from the same fits. Each is 12,740 bytes. All six require the exact model and kernel named in **files/registry.json**. These are experimental data files. They cannot be installed into an arbitrary model.
- **RESULT.md** explains the score, memory use and limitations. **TRIAL.md** records the original rules. The links in these two documents are relative to the [research directory](https://github.com/clocksmith/gamma/tree/main/projects/self_transform/inkling_warp_v15/switch).
- To check the evidence, extract the archive and run `python3 -B recount.py` in its root with Python 3.11 or later. This offline check uses the standard library. It checks file hashes, identities, switching records, the ordinary application, and search decisions. It grades each completed function using a small expression interpreter over 324 argument pairs. It never executes generated source.
- This regrade begins with the decoded text in **evidence/answers.json**. To recover these strings directly from token IDs, use the [repository instructions](https://github.com/clocksmith/gamma/tree/main/projects/self_transform/inkling_warp_v15/switch/README.md) with the pinned tokenizer. A new physical run additionally requires the model and compatible GPU. Hashes check consistency when compared to a trusted source. They do not authenticate the publisher or establish independent reproduction.

This development sample covers eight pairs. Keep the live application unchanged.
