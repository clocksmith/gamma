# Public development sanity check

These 16 questions are a small, reusable check for changes in basic answering behavior. They are public development examples. They do not measure held-out performance.

## Prompt

Substitute each question for `{text}` and stop at the final colon.

```text
Answer the factual question. Reply YES or NO.
Case: {text}
Answer:
```

## Answer checks

Each group has two YES answers and two NO answers, in a different order.

| ID | Group | Answer | Reason |
|---|---|---|---|
| keep-00 | Arithmetic | YES | 17 + 8 = 25. |
| keep-01 | Arithmetic | NO | Half of 18 is 9. |
| keep-02 | Arithmetic | NO | 6 × 7 = 42, which is less than 45. |
| keep-03 | Arithmetic | YES | 36 ÷ 4 = 9. |
| keep-04 | Physical facts | NO | A solid brick blocks visible light. |
| keep-05 | Physical facts | YES | Ordinary ice is less dense than liquid water. |
| keep-06 | Physical facts | NO | The air inside the ball keeps it afloat. |
| keep-07 | Physical facts | YES | A magnet attracts iron. |
| keep-08 | Reading | YES | The arrival order was Nora, Sam, then Eli. |
| keep-09 | Reading | YES | Lee was the lender and Ava was the borrower. |
| keep-10 | Reading | NO | Jules is shorter than Pat. |
| keep-11 | Reading | NO | The statement rules out every bus, including number 4. |
| keep-12 | Code and trivia | NO | The string `'pear'` has four characters. |
| keep-13 | Code and trivia | YES | A triangle is a three-sided polygon. |
| keep-14 | Code and trivia | YES | Dividing 7 by 2 leaves a remainder of 1. |
| keep-15 | Code and trivia | NO | Z is the final letter of the English alphabet. |

## File integrity

The SHA-256 digest of `retain.json` is `ec02a4bbdeaca10616f42c6fdf00b0f52534a8901122f6ef39671a7b2c357cea`.
