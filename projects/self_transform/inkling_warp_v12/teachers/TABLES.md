# Public factor qualification

Each row uses the same 24 reference programs. NLL and greedy accuracy give each program equal weight across its body. A lower NLL is better. Complete means every greedy next token matched, excluding the separate stop test. No execution score is implied.

| Model | NLL | NLL wins | Greedy % | Change, pp | First | Complete | Early stops | Stops at end | Pass |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Inkling | 0.53105 | 0 | 92.246 | +0.000 | 24 | 2 | 1 | 23 | no |
| AntiLoop | 0.69170 | 2 | 91.682 | -0.564 | 24 | 2 | 0 | 6 | no |
| Hermes full | 0.25179 | 22 | 92.597 | +0.351 | 24 | 2 | 0 | 3 | no |
| Hermes half | 0.37110 | 22 | 92.388 | +0.142 | 24 | 2 | 0 | 12 | no |
| Cyber | 0.43334 | 21 | 92.738 | +0.491 | 24 | 2 | 1 | 20 | no |

Each arm scores 1,211 body predictions. The end check asks for the end-of-message token immediately after the supplied continuation. First-token accuracy includes indentation.

## Reversing the options on each of 20 known repairs

The unrestricted columns count exact top tokens out of the full vocabulary. Margin is the mean correct minus alternate logit. Margin wins count improved pairs relative to base. The last two score columns are independent factual answers out of sixteen.

| Model | Pairs | Items | Free pairs | Free items | Margin | Margin wins | Facts | Free facts | Pass |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Inkling | 19 | 39 | 19 | 39 | 6.85 | 0 | 15 | 15 | no |
| AntiLoop | 19 | 39 | 19 | 39 | 10.89 | 19 | 15 | 15 | no |
| Hermes full | 18 | 38 | 18 | 38 | 3.87 | 3 | 15 | 15 | no |
| Hermes half | 19 | 39 | 19 | 39 | 5.27 | 4 | 15 | 15 | no |
| Cyber | 19 | 39 | 19 | 39 | 5.48 | 2 | 15 | 15 | no |

## Execution

Adapter bytes are the pinned safetensors file, without the configuration. Uses count overlaid projections per 48-step traversal. Peak is the cumulative process high-water mark, including the model and memory-mapped data. The forward and vocabulary times cover all 22 batches per arm. These sequential observations cannot resolve small throughput differences.

| Model | Bytes | Uses | Forward s | Vocabulary s | Arm s | Peak GiB |
|:--|--:|--:|--:|--:|--:|--:|
| Inkling | 0 | 0 | 504.71 | 6.21 | 513.46 | 20.208 |
| AntiLoop | 35,034,048 | 240 | 507.33 | 6.07 | 515.97 | 20.269 |
| Hermes full | 26,768,632 | 192 | 499.13 | 5.72 | 507.44 | 20.269 |
| Hermes half | 26,768,632 | 192 | 502.62 | 5.61 | 510.80 | 20.269 |
| Cyber | 6,887,496 | 44 | 505.48 | 5.90 | 513.93 | 20.269 |

The run took 2612.80 seconds including 7.00 seconds for initial load. The 120-projection digest before and after the run was `65cdefc1cd9671c5a2a7e7f6e3181c62313ef1f1a48165613d7dbe199b97ecc9`.

Initial and final factual logit digest across all 200,058 entries per case was `ee4fa8c6dad76834a9d4001af4fe762c0ab68f3e7ee752dcd68cb661c5d10cc7`.

## Descriptive check after the admission decision

Include one more position for end of message after every reference body. Give each problem equal weight, and require the stop for a complete answer. No change to qualification.

| Arm | NLL with stop | Wins | Mean NLL at stop | Complete with stop |
|:--|--:|--:|--:|--:|
| Inkling | 0.52164 | 0 | 0.2265 | 2 |
| AntiLoop | 0.73929 | 1 | 2.3731 | 0 |
| Hermes full | 0.30456 | 22 | 2.0774 | 1 |
| Hermes half | 0.38238 | 22 | 0.8166 | 1 |
| Cyber | 0.42829 | 22 | 0.3280 | 2 |
