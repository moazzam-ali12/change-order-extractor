# Stress test of the confidence score

Planted errors, no model involved. It shows what the score can and cannot notice.

| Planted error | Cases | Average score | Score below threshold | Document flagged |
|---|---|---|---|---|
| invented, one reading | 80 | 0.11 | 80/80 | 80/80 |
| invented, both readings | 80 | 0.59 | 78/80 | 80/80 |
| missed, one reading | 65 | 0.34 | 65/65 | 65/65 |
| wrong number from the page, one reading | 17 | 0.21 | 17/17 | 17/17 |
| wrong number from the page, both readings | 17 | 0.71 | 13/17 | 15/17 |

AUROC, right fields against planted errors: 0.99

| Score band | Fields | Average score | Actually right |
|---|---|---|---|
| 0.00 to 0.50 | 170 | 0.22 | 0% |
| 0.50 to 0.70 | 83 | 0.62 | 0% |
| 0.85 to 0.95 | 25 | 0.90 | 100% |
| 0.95 to 1.00 | 80 | 0.95 | 92% |

## Errors that got through without a flag

- CO-04 `schedule_impact_days` = `75` (wrong number from the page, both readings, score 0.95)
- CO-05 `date` = `2025-11-10` (wrong number from the page, both readings, score 0.95)
