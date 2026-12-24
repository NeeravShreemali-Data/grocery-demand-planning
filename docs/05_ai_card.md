# AI card: questions in plain language

| | |
| --- | --- |
| Purpose | Let a planner ask "Which store had the worst accuracy?" and get a checked answer |
| Model tested | Qwen3 4B Instruct, open weights, on a laptop through Ollama |
| Also supported | Claude through the API. **Not run live yet** |
| Not allowed | Write SQL, write a figure, change data, or answer outside the forecast results |

## How it works

1. The model fills in a small form: a measure, a grouping and filters, chosen from fixed lists.
2. Code checks the form. Anything not on the lists is refused, with one chance to correct it.
3. Code builds the query and writes the answer, always saying which period, method and filters it used, so a misunderstanding is visible.

So the model can misunderstand a question, but it cannot invent a number or touch the database.

## Results

36 questions with known answers: 16 used to improve the instructions, 20 kept apart. An answer counts only if it returns exactly the right rows, or
declines when it should.

| | Tuning (16) | Unseen (20) |
| --- | --- | --- |
| Keyword rules, no AI | 11 | 9 |
| Local model, first instructions | 11 | 16 |
| **Local model, final instructions** | **14** | **17** |

About 6 seconds a question. The local model declined all 6 unseen questions it should not answer; the rules answered 4 of them.

**What went wrong in run 1:** it answered "units sold" with dollars of error. The instructions were changed because of the tuning questions only, though I had also
seen some unseen replies in the log by then.

**What still goes wrong (3 of 20 unseen):**

- "Which method has the lowest WMAPE in HOBBIES_2?" and "Bias by month for foods": it left out the grouping and gave one overall figure.
- "How big was the forecast error in household products?": it answered in dollars, not percent. That reading is defensible; it is still counted as wrong.

One tuning question failed because the local server returned an error on the first call. It is counted as wrong.

**17 of 20 is useful, not dependable.** Three wrong answers in 20 means a planner must read the scope line before using a figure.

## Where AI was not used

The reasons on the exception list are written by SQL, not by a language model. In my emergency department project a template did a fixed report as well as a
model did, so there was no reason to add one here. The M5 items have no names or descriptions, so there is no text for a model to read either.
