# How to write a task

Each task asks for one whole WGSL compute shader. The questions test a language model. You won't see its answers or its mistakes, and you shouldn't guess at them: write what a careful graphics programmer would need in real work.

[examples.mjs](examples.mjs) shows two tasks, and [run.mjs](run.mjs) runs them. Export an array `tasks`. Each task has:

| Field | Holds |
| --- | --- |
| `name` | a short name in snake_case |
| `spec` | what the shader must do, in 40 to 150 words of plain English. It settles everything the grader checks: sizes, order, rounding, ties, short last blocks, what is left alone. It doesn't give the method away unless the task is about that method |
| `interface` | the declarations every answer has to start from: structs and bindings, all in `@group(0)`, bindings numbered from 0, at most 7 |
| `buffers` | for each binding its `kind` (`uniform`, `read`, `write`) and `type` (`u32`, `i32`, `f32`, or an array of these for the words of a struct, padding included) |
| `cases(rand)` | at least 4 sets of buffer contents, with edge cases: size 1, a short last block, a size that is no multiple of the workgroup. `rand()` gives 0 to 1. Outputs start with contents that a shader which writes nothing can't get right |
| `groups(c)` | how many workgroups are started. The spec must say it, as well as the workgroup size, wherever an answer depends on it |
| `js(c)` | a reference in JavaScript, written from the spec and not translated from the shader: for each `write` binding that is checked, the values of its first elements |
| `tol` | for `f32`: the largest error, relative above 1 and absolute below. 1e-4 if left out |
| `good` | a correct shader. The entry point is `main` |
| `bad` | 3 shaders that compile and are wrong for different reasons, each with `why`. Take mistakes a person could make. The cases must catch all of them |

**Rules**

- Core WGSL only. No `enable` line, no subgroups, no `f16`, no textures.
- 15 to 60 lines in the good shader. No task that is one formula for each element. At least half need shared workgroup memory, a barrier, atomics or several stages in one shader.
- Another correct method must pass too. Where a result depends on the order of additions, choose `tol` for it. Where several results are right, the spec picks one.
- No race: the result may not depend on which workgroup runs first.
- At most 65,536 elements in a buffer and 256 workgroups. A loop that waits at a barrier may take 2,048 rounds, all other loops together 100,000 steps for each invocation.
- Tasks differ in what they compute, not only in names or numbers.
- Write everything yourself. Copy nothing from any repository or web page.

**Done** means that `node run.mjs --check YOURS.mjs` ends with every good answer passing and every broken one compiling and failing. Then read each spec again as if you had only that and the interface: could a correct reading give another result? If so, fix the spec.
