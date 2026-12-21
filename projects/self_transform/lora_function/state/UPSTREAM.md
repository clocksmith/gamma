# The #3 author's question maker and scorer

`halo_state/generator.py`, `halo_state/machine.py` and `halo_state/readout.py` are byte-for-byte copies of `competition/state_tracking/` in [ericzhou12/halo at c074088f07ec178ec424f24745a26b853947cf7e](https://github.com/ericzhou12/halo/tree/c074088f07ec178ec424f24745a26b853947cf7e/competition/state_tracking), licensed Apache-2.0 by their authors. `halo_state/__init__.py` is ours and empty, so that generator.py's relative import works.

| File | SHA-256 |
| --- | --- |
| generator.py | `9cbb4fb56b60a2b324210530a20bdb6768f94154bed0ab890ff6a80ed3a31edd` |
| machine.py | `bb677b2240c94eed8bcacdd27b7c4962b32d406a50bed717166fd929b9263888` |
| readout.py | `f84fae249a984fac1af04afe09ef598e81f075edf4377f3163533b195f0b771a` |

At seed 0 with 10 sets, `generate('dev', 10, 0)` and `generate('heldout', 10, 0)`, written one JSON object a line with sorted keys, give the published [development and held-out files](https://huggingface.co/datasets/erichyzhou/inkling-2-mini-state-tracking-eval/tree/31199641c3813f8531e0cba300df075d72595011) exactly: `90249d67…` and `40d9c788…`.
