# How to write a task

Each task is one request that a person might really send, with a program that decides whether the reply is right. The tasks test a language model. You won't see its answers or its mistakes, and you shouldn't guess at them: write what someone would need in real work.

[examples.mjs](examples.mjs) shows two tasks. Export an array `tasks`. Each task has:

| Field | Holds |
| --- | --- |
| `name` | a short name in snake_case that starts with its kind |
| `kind` | one of the kinds given to you |
| `level` | `easy`, `medium` or `hard`, for a skilled person |
| `ask` | the whole request, 40 to 450 words with any data. It settles everything the check looks at: order, ties, rounding, empty input, spelling of names, the form of the reply. It ends by saying what to reply with: the code in one code block, or the text only |
| `check(reply)` | returns `null` if the reply is right, or else one sentence about the first thing that is wrong, as a tester would report it. It may name the input and the expected output |
| `good` | a right reply, written by you |
| `bad` | at least 3 replies that look right and are wrong for different reasons, as `{ why, reply }`. Take mistakes a person could make |

**Rules**

- Eight tasks for each kind, in this order of levels: medium, hard, easy, medium, medium, hard, easy, medium. The eight differ in what they ask, not only in names or numbers.
- **Any right reply must pass.** Another method, another order where the request leaves it open, extra spaces at line ends, or a code block where text was asked for: none of these may fail it. Check results, never the wording of code.
- **A wrong reply must fail.** For code, run at least 4 inputs, with edge cases: empty, one element, ties, negative or missing values where the request allows them. The request mentions every rule that these inputs need.
- Where a short program could do the job without reading the request's language, the job must be writing that program. Where the reply is text or data, the request must need reading or judgement.
- Code from a reply runs only through [box.mjs](box.mjs). Never use `eval`, `vm`, `new Function` or `child_process`. A regular expression from a reply runs in `box.node`, because it can take forever.
- `check` gives the same verdict every time: no clock, no chance, no network, no file outside the box.
- Write everything yourself. Copy nothing from a repository, a book or a web page.

**Done** means that `node run.mjs --check YOURS.mjs` says "all good replies pass and all bad ones fail". Then read each request again as if you had only that. Could a careful reader reply differently and be marked wrong? If so, fix the request or the check.
