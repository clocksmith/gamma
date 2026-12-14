# First token in unrestricted generation

After seeing that none of the compressed fits produced a complete answer, we checked how early the divergence was visible. The native grammar starts with fn. Def starts a Python-style declaration and an opening parenthesis does not introduce a native definition. Same counts byte-identical sequences of IDs against base. This is descriptive, with no prefix intervention or model refit.

| Run | Method | fn | def | Open parenthesis | Other | Same as base |
|---|---|---:|---:|---:|---:|---:|
| small | adjacent | 0 | 5 | 3 | 0 | 7 |
| small | base | 0 | 4 | 4 | 0 | 8 |
| small | block | 0 | 5 | 3 | 0 | 7 |
| small | combined | 0 | 5 | 3 | 0 | 7 |
| small | cross | 0 | 5 | 3 | 0 | 7 |
| small | halves | 0 | 7 | 1 | 0 | 5 |
| small | heads | 0 | 6 | 2 | 0 | 6 |
| small | minus-both | 0 | 5 | 3 | 0 | 7 |
| small | minus-phase | 0 | 5 | 3 | 0 | 7 |
| small | minus-waves | 0 | 5 | 3 | 0 | 7 |
| small | phase | 0 | 5 | 3 | 0 | 7 |
| small | real | 0 | 5 | 3 | 0 | 7 |
| small | seed | 0 | 4 | 4 | 0 | 8 |
| small | sparse | 0 | 4 | 4 | 0 | 8 |
| small | translation | 0 | 5 | 3 | 0 | 7 |
| small | waves | 0 | 5 | 3 | 0 | 7 |
| small | wide | 0 | 6 | 2 | 0 | 6 |
| large | base | 0 | 4 | 4 | 0 | 8 |
| large | q2 | 8 | 0 | 0 | 0 | 0 |
| large | rank4 | 8 | 0 | 0 | 0 | 0 |
| large | sibling | 8 | 0 | 0 | 0 | 0 |
| large | teacher | 8 | 0 | 0 | 0 | 0 |
