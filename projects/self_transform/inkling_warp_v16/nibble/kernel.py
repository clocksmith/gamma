"""Recode the same packed expert values without changing scales, routes or reductions."""
from hashlib import sha256
from pathlib import Path
import sys
from importlib.util import spec_from_file_location, module_from_spec

HERE = Path(__file__).resolve().parent
PIN = 'f490ae16ee70e59c9ec84ad3ca51e4b094cbf372b054960b729bc658e1e00339'
SHADERS = {
    'part-mxfp8.wgsl': 'a234d3d620dc2387390b68f906b4746ad954966ac5cb68141c58fd337efd9037',
    'part-nvfp4.wgsl': '35c7ee2812212a4cb8f0d4625233323b057cef60c67f8c8a7512a0e6e462ae12',
}

FOUR = """fn decode_e2m1(nibble: u32) -> f32 {
    let mag = nibble & 7u;
    // In f32 units of 2^22, positive zero and one half have codes 0 and 252.
    // The six normal values are consecutive codes 254 to 259.
    let magnitude = select(252u * mag, 252u + mag, mag >= 2u);
    return bitcast<f32>(((nibble & 8u) << 28u) | (magnitude << 22u));
}

"""

EIGHT = """fn decode_e4m3fn(code: u32) -> f32 {
    let mag = code & 127u;
    let normal = (960u + mag) << 20u;
    let small = bitcast<u32>(f32(mag) * 0.001953125f);
    let finite = select(small, normal, mag >= 8u);
    return bitcast<f32>(((code & 128u) << 24u) | select(finite, 0x7fc00000u, mag == 127u));
}

"""


def shader(name, data):
    assert sha256(data).hexdigest() == SHADERS[name]
    text = data.decode()
    width = 4 if name == 'part-nvfp4.wgsl' else 8
    count = 16 if width == 4 else 32
    f = 'decode_e2m1' if width == 4 else 'decode_e4m3fn'
    stop = '@compute' if width == 4 else 'fn decode_ue8m0'
    # Addresses of both block formats are divisible by four. Fetch each word once.
    text = (text[:text.index('fn read_weight_byte')] +
            text[text.index('fn read_scale_byte'):text.index('fn '+f)] +
            (FOUR if width == 4 else '') + EIGHT + text[text.index(stop):])
    a = text.index('        for (var j = 0u;')
    b = text.index('        acc = fma(block_dot, block_scale, acc);', a)
    assert text.count('for (var j') == 1 and 'var block_dot' in text[:a]
    lines = []
    for i in range(count):
        word, shift = divmod(i * width, 32)
        if shift == 0:
            lines.append(f'let w{word} = expert_weights[(byte_base >> 2u) + {word}u];')
        arg = f'(w{word} >> {shift}u) & {(1 << width)-1}u'
        lines.append(f'block_dot = fma(input[in_base + k_base + {i}u], {f}({arg}), block_dot);')
    text = text[:a] + ''.join('        '+x+'\n' for x in lines) + text[b:]
    return text.encode()


def change(name, data):
    return shader(name, data) if name in SHADERS else data


def assemble(src, dest, mode):
    # Use the existing manifest-checked packager in a private module.
    spec = spec_from_file_location('packed_worker', HERE.parent/'resident/build.py')
    pack = module_from_spec(spec)
    spec.loader.exec_module(pack)
    pack.OLD = PIN
    pack.modify = change
    pack.assemble(src, dest, mode)
    assert set(SHADERS) <= {p.name for p in (dest/'worker/doppler').iterdir()}


if __name__ == '__main__':
    assemble(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
