# llm-math-proof-eval

A small, verifier-backed benchmark of Claude models on competition-style math
and short proof problems:

- **20 problems** in algebra, number theory, combinatorics and calculus, plus closed-form proof items. Every gold answer is re-derived by brute force or CAS in the test suite.
- **A SymPy grader** that checks symbolic equivalence: `\frac{n \cdot 2^n}{2}` matches `n*2**(n-1)`, and `0.5` matches `1/2`, but a decimal like `-1.0888` does not match `-π ln 2 / 2`.
- **An async runner** that calls the Claude Messages API, grades each answer, prices every call from its token usage, and writes a markdown report.
- **Lean 4 proofs** (over Mathlib) of three gold answers, so those labels are theorems and not just entries in an answer key.

It runs out of the box **with no API key**, using bundled synthetic sample data.

## Why verifier-backed math eval matters for model selection

Choosing a model for math-heavy work is a cost/accuracy trade-off, and you
need trustworthy numbers on both sides:

1. **String matching under-counts correct answers.** `22/7 - pi`, `\frac{22-7\pi}{7}` and `(22 - 7 pi)/7` are the same number. Exact-match grading marks two of them wrong and penalizes models for notation instead of mathematics. A symbolic grader removes that noise, so accuracy differences between models are real differences.
2. **LLM-as-judge graders drift and can be persuaded.** A CAS gives the same verdict every time, and a confident wrong derivation can't talk it round. Every verdict is also labelled with how it was reached (`exact`, `spot`, `numeric`, `mismatch`, ...), so it can be audited.
3. **Gold labels can be wrong.** That is why every answer here is recomputed independently in `tests/test_problems.py`, and why three are proved in Lean. An eval is only as trustworthy as its answer key.
4. **Cost per correct answer is the number that decides deployments.** Thinking tokens are billed as output, so a model that thinks longer can cost more per problem but less per *correct* problem. The report shows both.

## Quick start

```bash
pip install -r requirements.txt

# No key needed: re-grade the bundled synthetic results and render the report
python run_eval.py --from-results sample_results.jsonl

# Tests (offline, no API calls)
pytest

# Grader self-tests
python grader.py
```

### Live run (makes paid API calls)

```bash
cp .env.example .env          # put your key in .env (git-ignored), or:
export ANTHROPIC_API_KEY=...

python run_eval.py --limit 5                                   # smoke test, default model
python run_eval.py                                             # all 20 problems
python run_eval.py --models claude-opus-5-5,claude-sonnet-5-5,claude-haiku-5-5
python run_eval.py --effort max --concurrency 8
python run_eval.py --models claude-opus-5,claude-sonnet-5,claude-haiku-4-5   # previous generation
```

If `ANTHROPIC_API_KEY` is not set, `run_eval.py` prints instructions and exits
with status 0, without making any API call.

| Flag | Default | Meaning |
|---|---|---|
| `--models` | `$EVAL_MODEL` or `claude-opus-5-5` | comma-separated model IDs |
| `--effort` | `high` | `low` / `medium` / `high` / `xhigh` / `max` (`output_config.effort`) |
| `--limit N` | all | only the first N problems |
| `--max-tokens` | 64000 | per-request output cap (thinking + answer) |
| `--concurrency` | 4 | parallel requests |
| `--from-results F` | - | re-grade an existing JSONL and render the report; no API calls |
| `--out`, `--report` | `results/run-<ts>.jsonl`, `results/report.md` | output paths |

**API details.** Requests use adaptive thinking (`thinking: {"type": "adaptive"}`) with an explicit effort level, and they stream (`get_final_message()`) so long reasoning doesn't hit HTTP timeouts. On models that support it, the server-side refusal fallback (`fallbacks: "default"`) is enabled. If a fallback serves a request, cost is priced at the serving model's rates and the result records `served_model`. Refusals, `max_tokens` truncations and API errors are recorded and count as incorrect. The key is read only from the environment or `.env`.

**Cost.** `cost_usd = input_tokens × input_price + output_tokens × output_price`, using the API-reported `usage` and the list-price table `PRICING` in `run_eval.py` (USD per 1M tokens). Thinking tokens are included in `output_tokens`. Edit the table if prices change. Unknown models report `n/a`.

## Repository layout

```
problems.jsonl              20 problems: id, topic, difficulty, format, statement, answer
grader.py                   SymPy equivalence grader + self-tests (python grader.py)
run_eval.py                 async runner, cost tracking, markdown report
sample_results.jsonl        SYNTHETIC results (60 rows: 3 models x 20 problems)
results/report.md           report of the live run of 2 Nov 2026
scripts/make_sample_results.py   seeded generator for the synthetic sample
proof_bench.py              proof benchmark: lemmas from recent papers, blind LLM judge
results/proof_bench_report.md    aggregate proof-benchmark scores (items stay private)
results/proof_bench_report_second_judge.jsonl   per-proof verdicts of the two judges
lean/                       Lean 4 + Mathlib proofs of NT-01, PRF-02, PRF-03
reviews/strand_logrank/     proof review of two log-rank lemmas (STRAND), exact checks
tests/                      offline pytest suite
```

## Problem set

| Topic | Count | Examples |
|---|---|---|
| Algebra | 4 + 2 proof | power sums of cubic roots (Newton's identities), the exponent-equation trap `b^e = 1`, constrained extrema |
| Number theory | 5 | modular powers, cubic residues mod 1001 via CRT, divisibility tricks, Legendre's formula |
| Combinatorics | 4 + 1 proof | derangements, ballot/Catalan paths, bounded compositions via inclusion-exclusion |
| Calculus | 4 | `∫ ln sin x`, Dalzell's `22/7 - π` integral, series via partial fractions |

Each line of `problems.jsonl` looks like this:

```json
{"id": "CALC-04", "topic": "calculus", "difficulty": "hard", "format": "answer",
 "statement": "Evaluate the integral of x^4 (1 - x)^4 / (1 + x^2) dx from 0 to 1. ...",
 "answer": "22/7 - pi"}
```

`format: "proof"` items ask for a proof *and* a closed form. Only the closed
form is graded automatically. Grading the proof needs a rubric or formalization
(see `lean/README.md`).

**How the gold answers are verified.** `tests/test_problems.py` has one
independent verifier per problem: exhaustive enumeration (derangements of 8,
2^15 subsets, all residues mod 1001), exact rational arithmetic, or SymPy
integration and summation. CALC-02 is the one integral SymPy can't do in closed
form, so it is checked to 40 digits by numerical quadrature. The suite fails if
any stored answer disagrees with its verifier.

## How the grader works

1. **Extraction.** The prompt asks for a final line `FINAL ANSWER: <expr>`. The grader takes the last such line, otherwise the last `\boxed{...}`.
2. **Normalization.** Light LaTeX is converted (`\frac`, `\dfrac`, `\sqrt`, `\pi`, `\ln`, `\cdot`, `\left(...\right)`, `^`). A trailing `z =` and thousands separators are dropped.
3. **Safe parsing.** Model output is untrusted, and SymPy's parser calls `eval`. So input must pass a character and identifier whitelist, is parsed with `evaluate=False`, and powers with an exponent over 10,000 are rejected *before* evaluation (`9**9**9**9` can't hang the grader).
4. **Equivalence**, in this order:
   - `exact`: `simplify(pred - gold) == 0`;
   - `spot`: for answers in `n`, exact equality at n = 1..8;
   - `numeric`: agreement within 1e-25 at 50 significant digits, for constants SymPy can't simplify.

   Decimals are rationalized first, so a truncated decimal never matches an irrational gold answer.

## Results

Live run, 2 Nov 2026, effort `high`:

| Model | Accuracy | Total cost | Cost / correct | Mean output tokens |
|---|---|---|---|---|
| `claude-opus-5-5` | 100% (20/20) | $0.2861 | $0.0143 | 676 |
| `claude-sonnet-5-5` | 100% (20/20) | $0.0916 | $0.0046 | 419 |
| `claude-haiku-5-5` | 100% (20/20) | $0.0089 | $0.0004 | 853 |

The set is saturated: all three models solve every problem, so it now measures
cost only. The full report is in [`results/report.md`](results/report.md); the
synthetic sample (`sample_results.jsonl`) is kept so the pipeline runs without
a key. The proof benchmark below is the harder follow-up.

## Proof benchmark (private items)

`proof_bench.py` asks each model to **prove** a lemma or proposition taken from a
paper published in 2025-2026 in a peer-reviewed journal (JFA, Analysis & PDE,
GAFA, PLMS, J. Math. Pures Appl., SIAM J. Appl. Algebra Geom., J. Appl. Comput.
Topol., DCG, IMRN, Forum Math. Sigma, JCTA, JCTB, Combinatorica, CPC). Peer
review filters the statements; most arXiv first versions are from the second half
of 2025 or later, to limit contamination.

- The solver sees only the definitions and the statement.
- A judge model grades each proof **blind** (no model name) against the paper's
  key steps and known pitfalls, accepting different routes if they are rigorous:
  `correct` 1, `minor_gaps` 0.75, `major_gap` 0.25, `wrong` 0. A truncated or
  refused answer scores 0.
- Each proof is judged twice to measure judge consistency, and scores are split by
  arXiv date as a contamination check.
- Items, proofs and judgments are gitignored (`private/`); only
  `results/proof_bench_report.md` is published.

Run of 3 Nov 2026 (judge `claude-opus-5-5`, two repeats, effort `high`): Opus
0.95 (21/22 fully correct, 1 truncated), Sonnet 0.86 (19/22, 3 truncated),
Haiku 0.59 (13/22, 9 truncated at 64k output tokens). Every finished proof was
graded `correct`, with identical verdicts on all 53/53 repeats. A second,
independent judge (`claude-sonnet-5-5`, 5 Nov 2026, $1.97) agreed with Opus on
53/53 proofs (100%), so the ranking is decided by which model finishes within
the token budget, not by the grader. Details in
[`results/proof_bench_report.md`](results/proof_bench_report.md).

```bash
python proof_bench.py solve --models claude-opus-5-5,claude-sonnet-5-5,claude-haiku-5-5
python proof_bench.py judge --judge claude-opus-5-5 --repeats 2
python proof_bench.py judge --judge claude-sonnet-5-5 --repeats 1   # second judge
python proof_bench.py report

# previous generation, same prompts and 64k cap (December 2026)
python proof_bench.py solve --models claude-opus-5,claude-sonnet-5,claude-haiku-4-5 --max-cost 40
python proof_bench.py judge --judge claude-opus-5-5 --repeats 1
python proof_bench.py judge --judge claude-sonnet-5-5 --repeats 1

# solve again, under a larger cap, only the answers that were truncated at 64k;
# they are reported in their own section, so the main tables stay comparable
python proof_bench.py solve --models claude-opus-5-5 --max-tokens 128000 --retry-truncated
```

The report scores with the judge that has the most judgments (Opus); any other
judge is reported separately as an agreement check, proof by proof, in a
"Second judge" section and in `results/proof_bench_report_second_judge.jsonl`
(ids and verdicts only). Each model's mean score carries a 95% bootstrap interval
over items, and predecessor/successor pairs get a paired bootstrap of the difference.

Request parameters follow the model generation (`thinking_kwargs` in `run_eval.py`):
Claude 4.6 and later get adaptive thinking plus `output_config.effort`; the Claude 4.5
models reject both and get `{type: enabled, budget_tokens: max_tokens - 4000}`, so for
them "effort high" means a 60k thinking budget. Transient API errors are retried with
backoff; every solution and judgment records its output cap and the time of the call.

## Generation comparison (Nov vs Dec 2026)

On 10 Dec 2026 the direct predecessors of the November models solved the same 22
items with the same prompt, the same 64k output cap and the same two blind judges
(`claude-opus-5-5`, one repeat; `claude-sonnet-5-5`, one repeat). Scores are the
primary judge's; a truncated answer scores 0.

| Model | Mean score | 95% CI (bootstrap over items) | Fully correct | Truncated at 64k | Mean output tokens | Solve cost | Cost per proof |
|---|---|---|---|---|---|---|---|
| `claude-haiku-4-5` (Dec) | 0.07 | 0.02 to 0.11 | 0/22 | 1 | 40,100 | $4.42 | $0.201 |
| `claude-haiku-5-5` (Nov) | 0.59 | 0.36 to 0.77 | 13/22 | 9 | 47,000 | $0.52 | $0.024 |
| `claude-sonnet-5` (Dec) | 0.27 | 0.09 to 0.45 | 6/22 | 16 | 59,900 | $13.20 | $0.600 |
| `claude-sonnet-5-5` (Nov) | 0.86 | 0.73 to 1.00 | 19/22 | 3 | 18,500 | $4.08 | $0.185 |
| `claude-opus-5` (Dec) | 0.68 | 0.50 to 0.86 | 15/22 | 7 | 39,700 | $21.91 | $0.996 |
| `claude-opus-5-5` (Nov) | 0.95 | 0.86 to 1.00 | 21/22 | 1 | 14,500 | $6.49 | $0.295 |

Paired difference on the same items (successor minus predecessor, paired bootstrap):
Haiku +0.52 (95% CI +0.32 to +0.73), Sonnet +0.59 (+0.36 to +0.77), Opus +0.27
(+0.09 to +0.45). All three pairs are separated.

What separates the generations here, and what does not:

- **Every tier improved, and for two different reasons.** Opus 5 and Sonnet 5 lose
  points mostly by not finishing: 7/22 and 16/22 answers hit the 64k cap, against
  1/22 and 3/22 for their successors, and every proof they did finish was graded
  `correct` by both judges. The 5.5 models write the same proofs in a third to a
  quarter of the tokens. Haiku 4.5 is the opposite case: it finishes 21/22, spending
  about 40k tokens of thinking per item, but the visible proofs are 2 to 4 thousand
  characters of hand-waving, and both judges reject all of them (15 `wrong`, 6
  `major_gap` for Opus; Sonnet is stricter on three of them). Haiku 5.5 finished
  fewer proofs, but all 13 it finished were correct.
- **The judges still agree.** Same verdict on 92/95 proofs (97%); the three
  disagreements are `major_gap` vs `wrong` on Haiku 4.5 proofs, which does not change
  any ranking. Verdicts on finished 5.x proofs are `correct` without exception, so,
  as in November, the judges have not yet been tested on a borderline 5.x proof. The
  planted-error check was repeated on 10 Dec with the same outcome as in November:
  the half-deleted proof gets `major_gap`, the circular proof `wrong`, and the
  proof with a wrong inequality in a side case still passes as `minor_gaps`, so a
  single wrong numeric step in an otherwise sound proof can escape this judge.
- **What this run cannot say.** With 22 items a difference under about 0.2 is not
  resolvable; the Opus pair is separated only because the predecessor truncates. The
  judges were run once each in December (twice for Opus in November); the November
  repeats agreed 53/53, so a second repeat was dropped to stay within budget. A
  follow-up with a 128k cap (`--retry-truncated`) would show how much of the Sonnet 5
  and Opus 5 gap is finishing rather than reasoning; it was not run for budget
  reasons. `claude-fable-5-2` was not run on this benchmark either.

The December solve runs cost $39.53 and the two judges $4.07 (list prices from the
API-reported usage). Items, proofs and judgments stay in `private/`.

## Formal verification (Lean 4)

`lean/MathProofEval.lean` proves NT-01 (`3^2026 mod 1000 = 329`), PRF-02
(sum of cubes, for all `n`) and PRF-03 (telescoping sum, for all `n`, over ℚ).
Build with `cd lean && lake exe cache get && lake build`. These files were
written in a sandbox with no access to the Lean toolchain and have not been
compiled there. See [`lean/README.md`](lean/README.md) for build details and
for why formal proofs raise trust in an eval.

## Limitations

- 20 problems is a demo-sized set. Expect wide confidence intervals: one problem is 5 percentage points.
- Proof items are graded on the closed form only.
- Prices are list prices hard-coded in `PRICING`. Prompt caching and batch discounts are not modelled.
- The problems are classical, so some may appear in training data. The Lean section explains how to make contamination-resistant variants.
