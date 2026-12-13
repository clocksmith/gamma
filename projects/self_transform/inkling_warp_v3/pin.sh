set -eu
shasum -a 256 GATE.md launch.sh shader.mjs edit.wgsl packet.mjs qualify.mjs lattice.mjs supports.json diagnostic.json prompts.jsonl
cat <<'PINS'
4a648eca084219e6edc57d91e287b6aa127c00656a0dd2702f174ef9669b816e  chat-models.json
1b713bf2070fadaf47163e40a2ffde347d5c0c69d3296d77122b100400193941  node_modules/dopplerx/src/loader/inkling2-loop-loader.js
84ba28e018691457ea02714bbcc7f103ee25da67477cb7b9e5572b0951d70563  node_modules/dopplerx/src/inference/pipelines/text/loop/loop-layer-executor.js
9fc1c0621eab67e1457afeb7230ffb48360bbb0c0e0763daa41cd19638a47808  node_modules/dopplerx/src/inference/pipelines/text/generator/adapters/target-scoring.js
PINS
