# Results

11 documents, 99 fields. Small sample, so read these numbers with care.

- Fields right: 99/99 (100%)
  - The 6 samples: 54/54
  - My own test texts: 45/45
- Right among fields scoring 0.70 or more: 99/99
- Values given where the document has none: 0
- AUROC of the score: not defined (needs both right and wrong fields)
- Brier score (0 is best): 0.004

## Do the scores match reality?

| Score band | Fields | Average score | Actually right |
|---|---|---|---|
| 0.85 to 0.95 | 24 | 0.90 | 100% |
| 0.95 to 1.00 | 75 | 0.95 | 100% |

## Wrong fields

None.

## Review flag

| Document | Got | Expected |
|---|---|---|
| CO-01 | True | True |
| CO-02 | True | True |
| CO-03 | False | False |
| CO-04 | False | False |
| CO-05 | False | False |
| CO-06 | True | True |
| text-01-credit | False | False |
| text-02-sparse | True | True |
| text-03-injection | False | False |
| text-04-not-a-change-order | True | True |
| text-05-rejected | False | False |
