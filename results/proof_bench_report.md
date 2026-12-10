# Proof benchmark (private items)

22 items from peer-reviewed papers; proofs graded blind against the published key steps. Score per proof: correct 1, minor gaps 0.75, major gap 0.25, wrong 0, averaged over judge repeats. The 95% interval is a percentile bootstrap over items (10,000 resamples).

| Model | Proofs | Mean score | 95% CI | Fully correct | Unfinished | Solve cost | Cost per proof |
|---|---|---|---|---|---|---|---|
| claude-haiku-4-5 | 22 | 0.07 | 0.02 to 0.11 | 0/22 | 1 | $4.42 | $0.201 |
| claude-haiku-5-5 | 22 | 0.59 | 0.36 to 0.77 | 13/22 | 9 | $0.52 | $0.024 |
| claude-opus-5 | 22 | 0.68 | 0.50 to 0.86 | 15/22 | 7 | $21.91 | $0.996 |
| claude-opus-5-5 | 22 | 0.95 | 0.86 to 1.00 | 21/22 | 1 | $6.49 | $0.295 |
| claude-sonnet-5 | 22 | 0.27 | 0.09 to 0.45 | 6/22 | 16 | $13.20 | $0.600 |
| claude-sonnet-5-5 | 22 | 0.86 | 0.73 to 1.00 | 19/22 | 3 | $4.08 | $0.185 |

Generation comparison, successor minus predecessor on the same items (paired bootstrap):

| Predecessor | Successor | Items | Mean score difference | 95% CI | Separated? |
|---|---|---|---|---|---|
| claude-haiku-4-5 | claude-haiku-5-5 | 22 | +0.52 | +0.32 to +0.73 | yes |
| claude-sonnet-5 | claude-sonnet-5-5 | 22 | +0.59 | +0.36 to +0.77 | yes |
| claude-opus-5 | claude-opus-5-5 | 22 | +0.27 | +0.09 to +0.45 | yes |

Judge consistency: identical verdict on 53/53 proofs judged more than once.

| Model | Mean score, arXiv v1 before 2026-01-01 | on or after |
|---|---|---|
| claude-haiku-4-5 | 0.07 (n=21) | 0.00 (n=1) |
| claude-haiku-5-5 | 0.62 (n=21) | 0.00 (n=1) |
| claude-opus-5 | 0.67 (n=21) | 1.00 (n=1) |
| claude-opus-5-5 | 0.95 (n=21) | 1.00 (n=1) |
| claude-sonnet-5 | 0.29 (n=21) | 0.00 (n=1) |
| claude-sonnet-5-5 | 0.86 (n=21) | 1.00 (n=1) |

## Second judge (claude-sonnet-5-5)

Independent judge over the same proofs, 95 calls, $3.24. Same verdict as the primary judge (claude-opus-5-5) on 92/95 proofs (97%).

| Model | Mean score (claude-opus-5-5) | Mean score (claude-sonnet-5-5) |
|---|---|---|
| claude-haiku-4-5 | 0.07 (n=21) | 0.04 (n=21) |
| claude-haiku-5-5 | 1.00 (n=13) | 1.00 (n=13) |
| claude-opus-5 | 1.00 (n=15) | 1.00 (n=15) |
| claude-opus-5-5 | 1.00 (n=21) | 1.00 (n=21) |
| claude-sonnet-5 | 1.00 (n=6) | 1.00 (n=6) |
| claude-sonnet-5-5 | 1.00 (n=19) | 1.00 (n=19) |

Disagreements:

| Item | Model | claude-opus-5-5 | claude-sonnet-5-5 |
|---|---|---|---|
| top-01 | claude-haiku-4-5 | major_gap | wrong |
| top-05 | claude-haiku-4-5 | major_gap | wrong |
| top-06 | claude-haiku-4-5 | major_gap | wrong |

Per-proof verdicts of both judges: `proof_bench_report_second_judge.jsonl`.
