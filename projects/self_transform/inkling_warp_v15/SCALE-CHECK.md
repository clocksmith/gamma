# Preflight for the physical scaling screen

The original, unexecuted [shader at 24d8e173be](https://github.com/clocksmith/gamma/blob/24d8e173be6bbb6d53519126e9381b22ec3f9ed6/projects/self_transform/inkling_warp_v15/gpu/packed.wgsl) failed Dawn validation on line 15. It used `laneId_invocation_index` where WGSL requires `local_invocation_index`. The previous shader SHA-256 was f5fd93188322dc3ca19217faf977e75936b0c96f6a7e1b1df3814969992d6016. Only that name and the shader hash in SCALE.sha256 changed. Replacing it back reproduces those bytes. Every rank now passes pipeline creation on webgpu 0.4.0 using the null backend. That checks syntax and layout only.

The original [timing procedure](SCALE.md), workload, executable JavaScript digest and gates remain unchanged. Before collecting any measurement, require [the two-token check](gpu/scale_check.py) on all three real device stages to match the previously recorded twin control, including each boundary digest. It also checks active arithmetic at ranks 2, 4, 8 and 16 against the host reduction. Run it from here with `python3 -B gpu/scale_check.py receipts/scalecheck1` where the directory argument is the completed check run. Preserve any failed run separately.

The local watchdog uses the physical GPU lease, never stops existing providers and limits check and measurement groups to 900 and 3,600 seconds respectively. Host-specific SHA-256 identifiers for the staged invocation follow.

| Component | SHA-256 |
|---|---|
| Staged guard | 4fa5e7b245d8c810279f1c015b849f24e26d88345237f5c1120dae21358515ba |
| Device admission | f9980e1de5b064cf8e19fa9780036d99ba65929d79922fd9aa50c51a3c18bb4a |
| Allocation watchdog | ae8c6174c00b6acf34a12ef20ed3708f2d7599a6ee00b6f7be408fac2cc2d1db |
