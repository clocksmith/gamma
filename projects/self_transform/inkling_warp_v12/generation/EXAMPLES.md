# From functions to a reversible weight change

The model writes [Hemlock](https://hemlang.dev). The editor fits parameters in Python with PyTorch and applies them with an integer [C kernel](../lifts/pair.c). [The corresponding WGSL](../hybrid/gqa12.wgsl) targets WebGPU. The result here comes from CPU.

## What did the three-site program make Inkling say?

One request asks for a function called `beacon` that returns b minus one when a is no smaller than b, otherwise a plus five. A second asks for `feather` to return b minus a on unequal inputs and their product when equal. Here are the two generated answers from the learned sibling program. The public adapter and the four-example prompt also produced these functions.

```text
fn beacon(a, b) {
    if (a >= b) { return b - 1; }
    return a + 5;
}

fn feather(a, b) {
    if (a != b) { return b - a; }
    return a * b;
}
```

For example, `beacon(3,3)` returns 2 while `beacon(2,3)` returns 7. Equality also matters for `feather(3,3)`, which returns 9. We check every integer pair between −5 and 12 by parsing the arithmetic tree and evaluating it with a restricted interpreter. These outputs are data only.

Unedited Inkling wrote this expression for the first request.

```scheme
(define (beacon a b)
  (if (>= a b)
      (- b 1)
      (+ a 5)))
```

The independently trained weight translation missed one grammar check. It emitted this Rust-style definition for `clockwise`.

```rust
fn clockwise(a: i32, b: i32) -> i32 {
    if a == b { b + 7 } else { a - b }
}
```

Its branches represent the requested arithmetic. Keep it as a failure under the frozen specification. Correcting a language choice is not evidence that the rule was newly learned.

## What changed inside the network?

Read [pair_trace.py](pair_trace.py) to reproduce a single pair. Layer 17, output row 0, input columns 0 and 128 correspond to the same coordinate in two query heads that share a value head. The packet gives this row the multiplier 180. The first band's five signed bytes are −4, 14, 1, −15 and −16. Thus the two shifts are −2700 and −2880 in units of 2⁻²³. The first coefficient is a half-angle tangent in units of 1/1024. Scaling to a denominator of 16,384 gives −64. Applying the Cayley formula and rounding gives −128 as the middle shear coefficient.

Below, nearest rounds the product divided by 16,384 to the nearest integer with ties away from zero. The wave uses a pinned 1,024-entry sine table, multiplies by the fitted signed strength, divides by 64 and rounds the same way. Here is the combined case for an eligible pair, with integers wide enough for all intermediate products.

```c
// Apply
x -= nearest((int64_t)a*y);
y += nearest((int64_t)b*x);
x -= nearest((int64_t)a*y);
x += wave(y,p);
y += wave(x,q);
x += dx;
y += dy;

// Invert
y -= dy;
x -= dx;
y -= wave(x,q);
x -= wave(y,p);
x += nearest((int64_t)a*y);
y -= nearest((int64_t)b*x);
x += nearest((int64_t)a*y);
```

Each inverse sees the same conditioning coordinate and recomputes the same rounded integer. This proof needs identical coefficients and lookup table, unambiguous eligibility and a check for overflow at every program boundary. See the [domain checks](../lifts/README.md). The expression describes an invertible map of two integer coordinates. The nonlinear step need not be a holomorphic complex function. At inference the modified matrix still computes a linear projection of its input.

Run `python3 pair_trace.py` in this folder to decode the fitted program and print [each forward and inverse step](trace.json) for a demonstration pair. Run the live check in [REPLAY.md](REPLAY.md) to use local model words and match the C kernel. The latter also checks the return digest across all three edited matrices.
