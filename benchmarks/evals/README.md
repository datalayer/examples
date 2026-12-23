# The Evals of the Catalogue

An **eval** is one comparison of the catalogue: `contains`, `equals`,
`equals-expected`, `llm-judge`… A **benchmark** is a suite of cases that names
the evals it is graded with (see [`..`](../README.md)). This folder shows the
catalogue and grades a small benchmark **on this machine**: no account, no
service, no model.

| File | What it is |
|------|------------|
| `catalogue.py` | Lists the evals, shows one, grades outputs against a benchmark spec |
| `capitals.evalset.json` | Three questions: one graded with `equals`, two with the benchmark's `contains`, and a `pass_rate_threshold` report eval |
| `outputs.json` | Three answers to grade: the third is wrong on purpose |

## List and show

```bash
python catalogue.py ls              # agent benchmarks evals ls
python catalogue.py show contains   # agent benchmarks evals show contains
```

Each eval says whether it **runs**. The catalogue also lists evals the runner
does not execute (`is-instance`, `max-duration`, `precision-recall-evaluator`…):
a benchmark naming one is refused, with its name, before anything is graded or
launched. A case is never passed by an eval that did not run.

## Grade on this machine

```bash
python catalogue.py evaluate
# the same with the CLI:
agent benchmarks evals evaluate capitals.evalset.json --outputs outputs.json
```

```text
pass  france     exact match
pass  japan      all tokens found
FAIL  canada     missing tokens: Ottawa
evalset  contains: 1/2 cases passed contains
report   pass_rate_threshold: pass rate 0.67 ≥ threshold 0.60
Pass rate: 67% (2 of 3)
```

It exits 1 because a case failed. A case's own `evaluators` replace the
benchmark's `evalset_evaluators` for that case: `france` is graded with
`equals` only, `japan` and `canada` with `contains`. Report evals, here
`pass_rate_threshold`, run once over every case.

`llm-judge` asks a model, so it is left out of this offline example: a
benchmark that names it is graded by a judge on Datalayer when it runs there
(`agent benchmarks run`).

From [`..`](../README.md), `make evals-ls`, `make evals-show EVAL_ID=<id>` and
`make evals-evaluate` run the same.
