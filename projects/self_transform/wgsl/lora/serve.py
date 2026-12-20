"""The frozen no-thought WGSL worker with a LoRA added to the weights first. Other arguments as direct.py."""
from hashlib import sha256
import os
from pathlib import Path
import sys

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import direct
import generate

path = Path(os.environ['LORA'])
blob = path.read_bytes()
assert sha256(blob).hexdigest() == os.environ['LORA_SHA'], 'changed LoRA'
lora = torch.load(path, weights_only=True)


class Edited(generate.Folded):
    def __init__(self, root):
        super().__init__(root)
        for i, b in lora['b'].items():
            w = self.layers[i // 4][lora['names'][i % 4]]
            assert w.dtype == torch.float32 and w is self.d[f"model.layers.{i//4}.{lora['names'][i % 4]}"]
            w.add_(b @ lora['a'][i], alpha=lora['scale'])


if __name__ == '__main__':
    generate.Folded = Edited
    generate.serve = direct.serve
    p = generate.argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--notes', type=Path, required=True)
    p.add_argument('--arms', nargs='+', required=True)
    p.add_argument('--count', action='store_true')
    generate.execute(p.parse_args(sys.argv[1:]))
