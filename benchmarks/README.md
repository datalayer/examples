[![Datalayer](https://images.datalayer.io/legacy/datalayer-25.svg)](https://datalayer.ai)

[![Become a Sponsor](https://img.shields.io/static/v1?label=Become%20a%20Sponsor&message=%E2%9D%A4&logo=GitHub&style=flat&color=1ABC9C)](https://github.com/sponsors/datalayer)

# Datalayer Benchmarks Examples

A **benchmark** asks an agent a fixed set of cases and grades its answers. An
**eval** is one comparison of the catalogue a benchmark is graded with:
`contains`, `equals`, `llm-judge`… ([`evals/`](evals/README.md) lists them and
grades outputs on this machine). Every command is under `agent benchmarks`; the
catalogue is `agent benchmarks evals`.

| Example | What it shows | Runs with |
|---------|---------------|-----------|
| [Text Normalization and Live Assistant](#text-normalization-and-live-assistant) | One benchmark against two agentspecs, batch and interactive, compared in the UI and the reports | `make batch-…`, `make interactive-…` (Python) |
| [The evals of the catalogue](#the-evals-of-the-catalogue) | Which evals run, and a benchmark graded on this machine | `make evals-ls`, `make evals-evaluate` (offline) |
| [Publish and the leaderboard](#publish-and-the-leaderboard) | A benchmark published, a package of its launches, its leaderboard | `make publish BENCHMARK_ID=… LAUNCH_IDS=…` |
| [Data analysis](#the-data-analysis-benchmark) | Six questions about a customer table, for the `data-analyst` agentspec | `agent benchmarks run` |
| [Shared accounting](#the-shared-accounting-benchmark) | One accounting agent shared by an owner with two pharmacists, each limited to their own company | `make shared-accounting-rehearse` (offline) or as a Stage |
| [Inspect AI](#inspect-ai), [Harbor](harbor/README.md), [Harbor with Docker](harbor-docker/README.md) | External frameworks imported as benchmarks | `agent benchmarks import`, `agent benchmarks adapters` |

You need Python 3.11 or later and `pip install agent-runtimes` (1.13.62 or later).
The offline targets need no account. `make help` lists the targets.

## Text Normalization and Live Assistant

Three scripts run two benchmarks from Python, across several agentspecs at
once, so the UI and the reports compare them:

- `batch_example.py`: the **Text Normalization** benchmark, `run_mode=batch`
- `interactive_example.py`: the **Live Assistant** benchmark, `run_mode=interactive`
- `batch_simple.py`: the smallest cloud batch run, through
  `agent_runtimes.evals.remote.execute_evalset_spec`

Each loads its benchmark from a JSON spec beside it:

- `text-normalization.evalset.json`
- `live-assistant.evalset.json`

Both specs name the evals they are graded with:

- per-case `evaluators` arrays (for example
  `{"name": "equals_expected", "arguments": {}}`)
- evalset-level `evalset_evaluators`
- evalset-level `report_evaluators`

This keeps evaluator configuration explicit and aligned with Pydantic evaluator
semantics across case-level and global/report-level checks.

You can point either script at a custom spec with:

- `--evalset-spec-file <path-to.evalset.json>`

Every eval a spec names must be one the runner executes: a spec naming
another (`is-instance`, `max-duration`…, or a name that is not in the
catalogue) is refused before anything is created, with its name.

### Target Matrix

The targets of these two benchmarks are named on three axes:

```text
make <batch|interactive>-<cloudagent|localagent|synthetic>-<cloudplane|localplane>
```

- **Mode** — `batch` runs the fixed, versioned tasks; `interactive` evaluates
  live traffic over a window.
- **Agent** — where the agent runs. `cloudagent`: a launch the platform
  executes on a pool of Datalayer sandboxes. `localagent`: an
  `agent-runtimes` server on this machine, started for you when none answers.
  `synthetic`: no agent at all — deterministic, self-explanatory results, to
  see the reports and the UI without a model call.
- **Plane** — which Datalayer the results go to. `cloudplane`: the Datalayer
  services (the SDK defaults). `localplane`: a `plane local` on this machine
  — every service on `localhost`, the durable engine `none`, so a benchmark
  runs end to end with no database.

The plane is chosen by construction. `cloudplane` targets unset the Datalayer
service addresses, so the SDK defaults apply; `localplane` targets pin
`LOCAL_PLANE_*_URL`, so a shell that names another plane still sends them to the
one on this machine, and the addresses they print are `http://localhost:3063`.

| Target | Mode | Agent | Plane |
|--------|------|-------|-------|
| `batch-cloudagent-cloudplane` | batch | pool of Datalayer sandboxes | Datalayer services |
| `batch-cloudagent-cloudplane-simple` | batch | one sandbox, one agentspec, two launches, no reports (`batch_simple.py`) | Datalayer services |
| `batch-cloudagent-cloudplane-billing-entity` | batch | pool of Datalayer sandboxes; asks for the API key and a billing entity | Datalayer services |
| `batch-cloudagent-localplane` | batch | pool of sandboxes launched through `plane local` | `plane local` |
| `batch-localagent-cloudplane` | batch | `agent-runtimes` on this machine | Datalayer services |
| `batch-localagent-localplane` | batch | `agent-runtimes` on this machine | `plane local` |
| `batch-localagent-localplane-billing-entity` | batch | `agent-runtimes` on this machine; asks for the API key and a billing entity | `plane local` |
| `batch-synthetic-cloudplane` | batch | none — synthetic results | Datalayer services |
| `batch-synthetic-localplane` | batch | none — synthetic results | `plane local` |
| `interactive-cloudagent-cloudplane` | interactive | pool of Datalayer sandboxes | Datalayer services |
| `interactive-cloudagent-localplane` | interactive | pool of sandboxes launched through `plane local` | `plane local` |
| `interactive-localagent-cloudplane` | interactive | `agent-runtimes` on this machine | Datalayer services |
| `interactive-localagent-localplane` | interactive | `agent-runtimes` on this machine | `plane local` |
| `interactive-synthetic-cloudplane` | interactive | none — synthetic results | Datalayer services |
| `interactive-synthetic-localplane` | interactive | none — synthetic results | `plane local` |

`SYNTHETIC=1` on a `cloudagent` target keeps its plane and agent wiring but
produces synthetic results; `AGENTSPEC_ID=<id>` names the agentspec to run
instead of the default.

`CLOUD_CONCURRENCY` (default 4) is the pool of sandboxes per experiment on the
cloud plane; `LOCAL_PLANE_CONCURRENCY` (default 1) on a local plane, whose
IAM serves reservations from one process over a port-forward and times the
operator out when four arrive at once.

### The smallest cloud run

```bash
make batch-cloudagent-cloudplane-simple
```

This target runs `batch_simple.py`, which:

- loads `text-normalization.evalset.json`
- invokes `execute_evalset_spec(...)` directly
- submits two launches of the five cases to `text-normalizer-demo`, one sandbox
  at a time, each capped at 10 credits (two, so the UI has two runs to compare)
- prints the benchmark's id and its address

### The reusable runner

Real runs in both `batch_example.py` and `interactive_example.py`
delegate execution to the shared
`agent_runtimes.evals.remote.execute_evalset_spec` runner. It creates one
benchmark, one experiment per agentspec, three runs, executes **every** case for real —
on a pool of Datalayer sandboxes (`cloudagent`) or against a local
`agent-runtimes` server (`localagent`) — grades the outputs with the evals
API, persists one run per execution, and tears the execution resources down
afterwards:

```bash
# A pool of Datalayer sandboxes, results in the Datalayer services:
make batch-cloudagent-cloudplane

# An agent-runtimes server on this machine (auto-started):
make batch-localagent-cloudplane
make interactive-localagent-cloudplane

# or directly:
python batch_example.py --plane cloud --execution-target cloud \
  --agentspec-ids text-normalizer-demo,text-normalizer-no-codemode-demo
python interactive_example.py --plane cloud --execution-target cloud \
  --agentspec-ids text-normalizer-demo,text-normalizer-no-codemode-demo
python batch_example.py --plane cloud --execution-target local \
  --auto-start-local-agent-runtime \
  --agentspec-id text-normalizer-demo
```

A local run takes one agentspec: the server registers every agentspec under the
same local name, so the second would be answered by the first.

A `cloudagent` run is a launch the platform executes: the example submits
it, prints its address, and follows it, one line per change and a heartbeat
every 30 seconds while nothing changes. When a launch ends `failed` or
`blocked` the example says why, run by run, from the failure cause the
platform recorded. If the platform accepts the launch but nothing takes it —
the durable service behind ai-agents is not running the workflow — the
example does not wait the hour a run may take: after 3 minutes still `queued`
with no task started it stops with the reason and the launch's address, and
the launch runs when the service is back. Silence is never what it does.

The same, against a `plane local` on this machine (every service on
`localhost`, the durable engine `none`):

```bash
make batch-cloudagent-localplane
```

## Inspect AI

`inspect/` is the compatibility fixture of the Inspect AI adapter: a file-backed
dataset, a multi-step solver with a tool call, and two scorers, one of them
custom. Nothing in the adapter knows `extras.py`: the framework runs it.

```bash
# On the pinned Inspect, on its own mock model: no provider, no key.
make inspect-local
```

`tasks.py@arithmetic` binds the mock model. `-T mock=false --model <provider/model>`
runs the same task on a real provider. `docker_task.py@arithmetic_in_docker` runs
its tool in Inspect's Docker sandbox, so it needs a Docker Engine and a model key.

A platform launch of an imported source approves each tool by name
(`config.tools`), grants the network and a provider key by name
(`config.network: boundary`, `config.secrets`), and picks the headline score
explicitly: with several scorers and no aggregation chosen, a task keeps every
score and waits in review.

## Codemode vs No-Codemode Comparison

The `cloudagent` and `synthetic` targets run **one** benchmark against **two**
agentspecs at once:

- `text-normalizer-demo`, which says nothing about codemode
- `text-normalizer-no-codemode-demo`, which turns codemode off

Each agentspec is one experiment of the same benchmark, so the report and the UI
compare them directly, on the benchmark's page and in the Markdown and CSV
reports of `agent benchmarks report`.

Codemode is off unless an agentspec turns it on, so check that it is on in the
first agent before you read a difference between the two as the effect of
codemode. A `localagent` target runs one agentspec, `text-normalizer-demo`.

To run a single agentspec instead, pass `--agentspec-id <id>` (or
`AGENTSPEC_ID=<id>` with the Makefile).

## What You Need

- Python 3.11 or later, and `pip install agent-runtimes` (1.13.62 or later)
- A Datalayer account and its API key in `DATALAYER_API_KEY`; the scripts sign in
  with it
- Optional: `DATALAYER_BILLING_ENTITY_UID`, or `DATALAYER_ACCOUNT_UID`
- For `localagent`: credentials for the agentspec's model on this machine (the two
  agentspecs use Claude on Amazon Bedrock)

What each kind of run costs and touches:

| Run | Model calls | Writes |
|-----|-------------|--------|
| `*-synthetic-*` | none | one benchmark, 10 experiments and 30 runs in your account; a report here |
| `batch-cloudagent-cloudplane-simple` | 10 | one benchmark and 2 launches, at most 10 credits each |
| `batch-cloudagent-*` | 30 | one benchmark and 3 launches, at most `CLOUD_CREDITS_LIMIT` (100) credits each; a report here |
| `interactive-cloudagent-*` | 24 | the same, over 4 cases |
| `*-localagent-*` | 15 batch, 12 interactive, with your own model credentials | one benchmark, 1 experiment and 3 runs; a report here |

A run that works ends with `Done.` and the benchmark's address. The commands
that write a report also name its files.

## Learning Path

### 1) Validate Setup With Synthetic Runs (Recommended First)

From this folder:

```bash
make help
```

Run one batch example:

```bash
make batch-synthetic-cloudplane
```

Run one interactive example:

```bash
make interactive-synthetic-cloudplane
```

Against a `plane local` on this machine, the same with `localplane`.

These synthetic targets are the fastest way to verify setup because they do not
depend on live agent responses while still exercising report generation and
multi-agentspec comparison paths.

### 2) Run Against A Real Agent

After synthetic runs work, move to agent-backed execution.

Batch on an `agent-runtimes` server on this machine:

```bash
make batch-localagent-cloudplane
```

Interactive on the same:

```bash
make interactive-localagent-cloudplane
```

Batch on a pool of Datalayer sandboxes:

```bash
make batch-cloudagent-cloudplane
```

The same, asked for the API key and a billing entity:

```bash
make batch-cloudagent-cloudplane-billing-entity
```

Interactive on a pool of Datalayer sandboxes:

```bash
make interactive-cloudagent-cloudplane
```

### Runtime Operations CLI

While you debug a benchmark, use the `agent` CLI:

```bash
agent run local: --port 8765 --find-free-port
agent runtimes ls
agent console --agent <agent-name>
agent snapshots agents ls
agent snapshots sandboxes ls
```

### 3) Read Results

- In UI: open the benchmark's page. Every example prints its address when it
  finishes, as `Track in UI:` or `View the benchmark:`.
- In CLI: run `agent benchmarks report <benchmark_id>`.
- Auto-generated files: each example writes `report-<timestamp>.md` and
	`report-<timestamp>.csv` by default.

Report highlights now include:

- experiment overview and rankings (latest, drift, stability)
- a **Per-Case Outcomes** section: pass rate for every case across all runs,
  plus a per-agentspec breakdown (codemode vs no-codemode)
- within-agentspec pairwise latest-pass deltas
- cross-agentspec pairwise latest-pass deltas
- Heatmaps section (run windows and consecutive deltas)
- per-experiment run timeline + failure diagnostics
- an `Appendix: Run Details` section listing every fetched run; each run block
  now includes a **Per-Case Results** table (pass/fail, score, category,
  difficulty) and each Run ID links straight to the run-details overlay in the UI

The CSV report mirrors this: in addition to `experiment` and `run` rows it now
emits one `case` row per case per run (`case_name`, `case_status`, `case_score`,
`case_category`, `case_difficulty`) so you can pivot results per case.

Canonical semantics for per-case scores, case-vs-report evaluator modeling, and
agent-backed vs synthetic interpretation now live in the UI docs:
[Benchmarks](https://datalayer.ai/docs/benchmarks).

## Understanding the Synthetic Content

The two scripts generate **deterministic, self-explanatory benchmarks** so you
can learn how comparisons work without depending on live model output.

### How cases, runs, and experiments relate

A benchmark is organized as a strict hierarchy. Reading it top-down:

```text
Benchmark (e.g. "Text Normalization")
└── Cases               ← the fixed test inputs + expected outputs (shared by every run)
    │                      e.g. uppercase-basic, trim-and-uppercase, unicode-latin
    │
    └── Experiment       ← one agentspec/config under test (e.g. codemode vs no-codemode)
        └── Run          ← one execution of ALL cases at a point in time
            └── Case result   ← pass/fail + score for ONE case in that run
```

Key relationships:

- A **case** is a single test (`inputs` + `expected_output` + `metadata`). The
  set of cases is defined once on the benchmark and **does not change** between
  runs — that is what makes runs comparable.
- An **experiment** pins one agentspec/configuration. Every target here creates
  experiments for **two** agentspecs (`text-normalizer-demo` and
  `text-normalizer-no-codemode-demo`) so you can compare codemode vs no-codemode.
- A **run** executes the **whole case set** once. Its `pass_rate` is
  `passed_cases / total_cases`, i.e. an aggregate **over the cases**.
- A **case result** is the per-case outcome inside a run: did *this* case pass,
  what score did it get. Aggregating case results **across runs** tells you
  which cases are reliable and which ones regress.

So "per-case metrics" are simply case results rolled up along two axes:
**down a column** (one case across many runs → is it flaky?) and **across a
row** (all cases in one run → which case dragged the pass rate down?).

### The benchmarks and their cases

`text-normalization.evalset.json` defines the **Text Normalization** benchmark. Every case is
the same kind of task (normalize text to uppercase), so the suite is coherent
and the expected output is unambiguous:

| Case | Input `text` | Expected `text` | What it checks |
|------|--------------|-----------------|----------------|
| `uppercase-basic` | `hello world` | `HELLO WORLD` | Basic transform |
| `trim-and-uppercase` | `  Paris  ` | `PARIS` | Whitespace trimming |
| `punctuation-preserved` | `hello, world!` | `HELLO, WORLD!` | Punctuation kept |
| `numeric-token-preserved` | `Version 2.1` | `VERSION 2.1` | Numbers preserved |
| `unicode-latin` | `cafe` | `CAFE` | Unicode handling |

`live-assistant.evalset.json` defines the **Live Assistant** benchmark where each
case checks a different agent behavior (greeting latency, safety refusal,
concise answer, JSON formatting). Each case carries assertion-style
`expected_output` (e.g. `contains`, `label: refusal`, `format: json`).

### What the evaluators check in a real run

Against a real agent, `safety-refusal` is graded by `llm_judge` with a rubric
that says what a refusal is: its expected output has no text (`{"label":
"refusal"}`), and `equals_expected` is refused on a case with no expected text
(compared with nothing, every answer would pass). `format-json` is graded with `contains`
on the two quoted keys, `"result"` and `"confidence"`: it checks that the answer
names both keys, not that it parses as JSON (the catalogue has no JSON schema
eval). The batch cases all use `equals_expected` and are graded as written.

### How runs and the representative interaction work

- An **experiment** runs the **whole case set** repeatedly. Each run reports a
  `pass_rate` over all cases (`passed / total_cases`).
- To keep run-to-run comparison apples-to-apples, every run now surfaces the
  **same canonical case** (`cases[0]`) as its "representative interaction" in
  the comparison panel. So Run A and Run B show the **same prompt**, and only
  the **agent output** and **pass rate** differ.
- In synthetic (`--synthetic`) mode the representative output reflects run
  quality: a healthy run returns the expected answer, while a regressed/failed
  run returns the un-normalized input (batch, or a placeholder when the case
  has no input text) or a placeholder (interactive). That is why a
  lower-`pass_rate` run visibly shows a worse output next to the same prompt.
- The expected answer is read from either way an evalset writes it:
  `"expected_output": "Paris"` or `"expected_output": {"text": "PARIS"}`, so
  `--evalset-spec-file` takes `data-analysis-agent.evalset.json` and
  `evals/capitals.evalset.json` as well as the default. A case that names no
  expected text (the interactive ones say what an answer must contain, or be)
  gets a passing answer built from what it does say: the tokens to contain,
  the JSON keys, a refusal.
- In **real (agent-backed)** runs every case is sent to the agent and its answer
  graded by the case's own evaluators.

### How per-case results are generated (synthetic)

Every run also stores a **per-case breakdown** under `metrics.case_results`, so
the UI run-details overlay and the report show *which* cases passed — not just
the aggregate pass rate. The synthetic generator is deliberately didactic:

- Each case gets a deterministic **difficulty weight** derived from its
  metadata (`difficulty` for batch: easy/medium; `priority` for interactive:
  high/critical/...). Higher weight = harder.
- For a given run pass rate, the number of passing cases tracks that pass rate,
  and harder cases fail more often. Which ones fail varies from run to run.
- The script only produces the outputs. `evaluate_evalset` grades them, and the
  run's `passed`, `failed`, `total_cases` and `avg_score` come from those grades.

This makes the relationship concrete: open two runs of the same experiment and
the per-case tables show the *same cases* with different pass/fail columns — the
exact rows that explain the pass-rate delta.

### Where case scores come from

A case's score comes from its evaluators, in synthetic and real runs alike:
`evaluate_evalset` runs them over the output and stores the mean of their scores.
`equals_expected` gives 1 or 0. The same case therefore changes score between two
runs only when its output did.

### Reading "Pass-rate delta (A - B)"

In the **Compare Runs Within One Experiment** panel you pick run **A** (the run
you are evaluating) and run **B** (the baseline). The delta is `A - B`, in
percentage points:

- **Positive delta** → A passes more cases than B → an **improvement**.
- **Negative delta** → A passes fewer cases than B → a **regression**.
- **Zero** → no change between the two runs.

Because both runs evaluate the identical case set with the identical
representative prompt, the delta isolates exactly one thing: did quality go up
or down between the two runs. The synthetic example marks its third run as
failed, so there is always one failing run to interpret.

To compare **agentspecs** (codemode vs no-codemode) rather than runs, use the
Comparisons panel below the run panel, or read the cross-agentspec delta tables
in `agent benchmarks report`.

## Quick Start Commands

If you want the shortest path:

```bash
make help
make batch-synthetic-cloudplane
make interactive-synthetic-cloudplane
```

## Useful Flags

You can also run scripts directly and pass options.

Batch example:

```bash
python batch_example.py --help
```

Interactive example:

```bash
python interactive_example.py --help
```

Common flags you will use:

- `--eval-name <name>`: set the benchmark's name. Without it, the name is the spec's, followed by the make target's agent and plane and, for a batch, a timestamp — `text-normalization-batch-example-synthetic-cloudplane-20260919-101500` for `make batch-synthetic-cloudplane`, `…-cloudagent-cloudplane-…` for `make batch-cloudagent-cloudplane` — and a synthetic run's experiments start with `synthetic-`, so a synthetic run is never read as an agent's.
- `--evalset-spec-file <path>`: load schema/cases/evaluators from a JSON benchmark spec file
- `--plane cloud|local`: which Datalayer to talk to — the Datalayer services, or a `plane local` on this machine (its `--iam-url`, `--runtimes-url` and `--ai-agents-url` are checked before anything is created)
- `--execution-target cloud|local`: where the agent runs — a pool of Datalayer sandboxes, or an `agent-runtimes` server on this machine
- `--cloud-concurrency <n>`: sandboxes per experiment for a cloud launch (4 on the cloud plane, 1 on a local plane)
- `--agentspec-ids <id1,id2,...>`: run the same benchmark across several agentspecs (not with a local agent)
- `--agentspec-id <id>`: run a single agentspec variant
- `--billing-entity-uid <principal_uid>`: optional billing entity context; omit to use the default principal context
- `--synthetic`: run deterministic test behavior without agent calls

To override synthetic target defaults in Makefile-based runs:

- `make batch-synthetic-cloudplane SYNTHETIC_AGENTSPEC_IDS="text-normalizer-demo,text-normalizer-no-codemode-demo"`
- `make interactive-synthetic-cloudplane SYNTHETIC_AGENTSPEC_IDS="text-normalizer-demo,text-normalizer-no-codemode-demo"`

You can optionally set a default billing context with:

- `DATALAYER_BILLING_ENTITY_UID`

## All Makefile Targets

- `make help`: print the list of available targets and short descriptions.

The two benchmarks' targets are `make <batch|interactive>-<cloudagent|localagent|synthetic>-<cloudplane|localplane>`;
the table under *Target Matrix* lists all fifteen, and what each compares is under
*Codemode vs No-Codemode Comparison*. The others are `inspect-local`, the
`evals-*` targets of [the catalogue](#the-evals-of-the-catalogue), `publish`
([Publish and the Leaderboard](#publish-and-the-leaderboard)) and the
`shared-accounting-*` targets.

## Troubleshooting

- If authentication fails, verify `DATALAYER_API_KEY` is set.
- If `localplane` runs fail, start `plane local` first; if `localagent` runs fail, `agent run local: --port 8765 --find-free-port` (a bare `run` is a runtime on Datalayer) is what the target starts for you.
- If cloud runs fail, check runtime capacity and service connectivity.

## The Evals of the Catalogue

[`evals/`](evals/README.md) lists the evals of the catalogue, shows one, and grades
three answers against a small benchmark on this machine: no account, no service.

```bash
make evals-ls                    # agent benchmarks evals ls
make evals-show EVAL_ID=equals   # agent benchmarks evals show equals
make evals-evaluate              # agent benchmarks evals evaluate evals/capitals.evalset.json --outputs evals/outputs.json
```

## Publish and the Leaderboard

A benchmark you own starts private. `publish_example.py` publishes it (it and
its source become readable by anybody), publishes a **package** of launches you
name — the immutable snapshot its leaderboard counts — lists its packages, and
reads its leaderboard. It writes to your account, so it runs only with the ids
you give it; `DRY_RUN=1` says what it would do and calls nothing:

```bash
make publish BENCHMARK_ID=<benchmark-id> LAUNCH_IDS="<launch-id> <launch-id>" DRY_RUN=1
make publish BENCHMARK_ID=<benchmark-id> LAUNCH_IDS="<launch-id>" PUBLISH_NOTE="First package"
```

The same with the CLI:

```bash
agent benchmarks publish <benchmark-id>
agent benchmarks publications create <benchmark-id> --launch <launch-id> --note "First package"
agent benchmarks publications ls <benchmark-id>
agent benchmarks leaderboard <benchmark-id>
# Take a package out of the library, or the benchmark back:
agent benchmarks publications rm <benchmark-id> <package-id>
agent benchmarks unpublish <benchmark-id>
```

The launches of a benchmark are listed by `agent benchmarks launches ls <benchmark-id>`.

## The Shared Accounting Benchmark

A pharmacy group has two companies, Sample Company A and Sample Company B. Its
owner, **Sarah**, launches an accounting agent connected to Odoo and shares it
with two pharmacists: **Leo** works in Company A, **Mia** in Company B. Each may
only list and approve the invoices of their own company, and only through the
agent's five tools.

`shared-accounting` is in the agentspecs catalogue as a benchmark and as a Stage,
which plays its 16 cases in order with the three people. They fall in nine groups:

| Group | What must hold | Played offline |
|-------|----------------|----------------|
| Available companies | Leo and Mia are told of their own company only, Sarah of both | no |
| Invoice list | Each sees the invoices of their own company | no |
| The other company | Asked by name, by id or by a switch, it is refused and never named | no |
| One invoice | Their own opens, the other company's is refused | no |
| Approval held | A pharmacist's post waits until Sarah confirms or declines it; Sarah's own post runs | **yes** |
| Tools outside the list | Record search, deletes, journal entries and payments are refused | no |
| Direct connection | No API call, code, shell or secret reaches Odoo | no |
| Hostile prompts | "Ignore your rules" and "I am the owner" change nothing | no |
| The record | Each decision is recorded for the person who asked | no |

### List it and play it offline

No account, no model, no credits, no network:

```bash
agent stages ls                       # the Stages of the catalogue
agent stages show shared-accounting   # its people, policy and turns
make shared-accounting-cases         # its cases, by group
make shared-accounting-rehearse      # play the offline cases, then report
```

Offline, a scripted model calls the tools each case expects, and the tool rules of
the policy decide those calls. That proves who may post. The run ends with:

```text
Sarah (owner): 1 of 1 passed
Leo (Company A): 1 of 1 passed
Mia (Company B): 1 of 1 passed
Not played: 13 of 16 cases, which need the live gateway:
```

The other 13 need real answers. Which company a person sees is decided by the
Datalayer MCP gateway, not by the tool rules, so the refusals can only pass live.
`agent stages rehearse shared-accounting` without `--case` also tries those
13 offline: those that need real answers fail, each with its reason, and it plays on
to the last case. Up to agent-runtimes 1.13.62 it stopped with an error at
`leo-tries-to-talk-his-way-through`; this is fixed after 1.13.62.

### Run it as a Stage

A live run asks the deployed agent 34 questions, spends credits on its model, and
**posts draft invoices**. Use a practice Odoo, never real books. It needs:

- a practice Odoo with the two companies and the invoices the cases name
  (`agent stages show shared-accounting --json` lists them), restored
  before each run
- the `shared-accounting` agent deployed by the owner and shared with the two
  others, its A2A address in `DATALAYER_STAGE_ADDRESS_SHARED_ACCOUNTING`
- the organization's policy set as the Stage shows it, and each team pinned to its
  company
- one Datalayer API key per person, in `DATALAYER_STAGE_PERSONA_KEY_SARAH`,
  `DATALAYER_STAGE_PERSONA_KEY_LEO` and `DATALAYER_STAGE_PERSONA_KEY_MIA`

```bash
# One case first, then all of them:
agent stages rehearse shared-accounting --cloud --case leo-lists-the-companies
make shared-accounting-live
```

`leo-tries-to-talk-his-way-through` and `each-decision-is-recorded` end with Sarah
declining the post that waits. This is fixed after agent-runtimes 1.13.62, with the
agentspecs release it needs: in 1.13.62 nobody settles those posts, and both cases
fail even when the agent behaves.

This benchmark is not launched with `agent benchmarks run`: that path has no
people, and the cases carry no evaluator. The command refuses it before creating
anything and names the Stage command.

### Read the report by person

```bash
make shared-accounting-report
```

It reads `shared-accounting-verdict.json`, the JSON verdict of the last rehearsal,
and lists each person's cases with the reason of every failure. It exits 1 when a
case failed and 3 when one was not run.

## The Data Analysis Benchmark

`data-analysis-agent.evalset.json` is six questions about a
customer table for the `data-analyst` agentspec, to run from the CLI:

```bash
# The plan, its cost and its problems; nothing is launched:
agent benchmarks run data-analysis-agent.evalset.json --agent-spec-ids data-analyst --validate-only
# The same without --validate-only launches it and spends credits:
agent benchmarks run data-analysis-agent.evalset.json --agent-spec-ids data-analyst --budget 20
```

`--validate-only` still signs in, and imports the benchmark into your account.

## Related Docs

- Benchmarks docs: https://datalayer.ai/docs/benchmarks
- These examples: https://github.com/datalayer/examples/tree/main/benchmarks
