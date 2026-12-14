# Replay and data use

Run **bash verify.sh** for a standard Python and shasum check of the archived decisions. This replays the masked-label scoring, retention counts, update order, membership in all four-way categories, hash checks and displayed tables. Use **WITH_TENSORS=1 bash verify.sh** with NumPy and CPU PyTorch for the additional numerical checks and adapter decoder. These checks recompute from model outputs. They cannot prove that a particular model produced them.

To repeat model training use the [pinned Jupiter CPU environment](../../inkling_warp_v11/duel/REPLAY.md) and an empty directory. Set STUDY to the absolute path of projects/self_transform. Set MODEL to the 282-shard checkpoint folder with the recorded tokenizer and manifest, and BANK to a directory containing the [unmodified training CSV](https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data/train.csv). No official test text or master distribution is required. In particular, do not copy the test CSV into the working directory. Use a single CPU job at a time and leave the memory guard enabled.

~~~sh
v12="$STUDY/inkling_warp_v12"
bash "$v12/service/stage.sh"
bash service/start.sh --fit
python3 -B judge_service.py trained . |cmp - qualification.json
~~~

The script runs the input checks and compiles the CPU kernels before fitting. Compare packet hashes, decisions and losses, allowing for system-dependent clocks. The prior weight and logit equality checks apply within the experiment. Different computers or math libraries can change the numerical trajectory. To continue a test with new training results keep all local outputs in that directory. Do not overwrite the archived scores.

The underlying [Banking77 data](https://github.com/PolyAI-LDN/task-specific-datasets/tree/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data) are credited to PolyAI, Casanueva et al., under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We combine eight categories into two decisions, attach local letter codes, filter duplicates and divide the public training data into two disjoint single-attribute training sets and a third development set. The published manifest contains row indexes, input digests, labels and token counts. Tokenized and raw requests remain outside the receipt. Only the preparation step used a second partition for removing duplicates and committing to an assessment subset. No evaluation or fit is authorized on that partition by this protocol.

Each LR12 binary has a sixteen-byte header, parameters for layers 11, 17 and 23 in order, and a 32-byte SHA-256 digest. Within a layer the factor of shape rank by 3072 comes first. The second factor has shape 2304 by rank. The float version uses little-endian FP32 values in row-major order. In the byte version each signed-int8 array is followed by one FP32 scale per component. The feature files have 2304 FP32 coefficients and one FP32 intercept each. They are ordinary external readouts of the normalized final hidden state. None of these files is a saved checkpoint.
