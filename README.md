[![Datalayer](https://images.datalayer.io/legacy/datalayer-25.svg)](https://datalayer.ai)

[![Become a Sponsor](https://img.shields.io/static/v1?label=Become%20a%20Sponsor&message=%E2%9D%A4&logo=GitHub&style=flat&color=1ABC9C)](https://github.com/sponsors/datalayer)

# ☰💡 Datalayer Examples

Examples for the modern Datalayer platform: **managed agents for data analysis** with governed execution, durable runtimes, and reproducible outputs.

Use this repository to explore:

1. Notebook-based AI and ML workflows on CPU/GPU
2. CLI-first remote execution and Ray job orchestration
3. Agent-oriented prompt workflows (MCP, Skills, Guardrails...)

Read more on [datalayer.ai](https://datalayer.ai) and in the [documentation](https://datalayer.ai/docs).

## Getting Started

```bash
pip install datalayer
git clone https://github.com/datalayer/examples.git datalayer-examples
cd datalayer-examples
```

## Example Catalog

1. [GPU checks](https://github.com/datalayer/examples/tree/main/gpu-check)
2. [PyTorch examples](https://github.com/datalayer/examples/tree/main/pytorch)
3. [LLM with CPU vs GPU performance comparison](https://github.com/datalayer/examples/tree/main/llm-inference-llama-cpp-comparison)
4. [GPU/CPU execution performance comparison](https://github.com/datalayer/examples/tree/main/gpu-vs-cpu)
5. [OpenCV Face Detection](https://github.com/datalayer/examples/tree/main/image-face-detection-opencv)
6. [Image Classifier with fast.ai](https://github.com/datalayer/examples/tree/main/image-classifier-fastai)
7. [Dreambooth](https://github.com/datalayer/examples/tree/main/image-diffusion-dreambooth)
8. [Text Generation with Transformers](https://github.com/datalayer/examples/tree/main/llm-text-generation-transformers)
9. [Sentiment Analysis with Gemma](https://github.com/datalayer/examples/tree/main/sentiment-analysis-gemma)
10. [Mistral Instruction Tuning](https://github.com/datalayer/examples/tree/main/llm-instruct-tuning-mistral)
11. [LLM Inference with llama.cpp + LangChain](https://github.com/datalayer/examples/tree/main/llm-inference-llama-cpp-langchain)
12. [Prompt examples for Jupyter MCP](https://github.com/datalayer/examples/tree/main/prompts)
13. [Ray CLI examples (`agent ray`)](https://github.com/datalayer/examples/tree/main/ray)
14. [Benchmarks examples (batch, interactive, the evals of the catalogue, publication)](https://github.com/datalayer/examples/tree/main/benchmarks)

## PyTorch Examples

The [pytorch](https://github.com/datalayer/examples/tree/main/pytorch) folder includes practical PyTorch baselines, starting with matrix multiplication for CPU/GPU throughput analysis.

It is useful to:

1. validate runtime and CUDA readiness
2. compare CPU and GPU execution characteristics on your setup
3. establish reproducible performance baselines before model training or inference experiments

## Ray CLI Examples

The [ray](https://github.com/datalayer/examples/tree/main/ray) folder contains Python scripts designed to be submitted with the Ray CLI of `agent` (`agent ray jobs submit --py @...`).

Included examples:

1. `hello_ray.py`: basic distributed map (`square`) with Ray tasks
2. `pi_monte_carlo.py`: distributed Monte Carlo estimation of pi
3. `actor_counter.py`: stateful actor pattern with multiple counters

## Benchmarks Examples

The [benchmarks](https://github.com/datalayer/examples/tree/main/benchmarks) folder runs benchmarks: a
fixed set of cases asked to agents and graded with the evals of the catalogue (`contains`, `equals`,
`llm-judge`…). Every command is under `agent benchmarks`; the catalogue of evals is `agent benchmarks evals`.

1. `batch_example.py` and `interactive_example.py`: one benchmark against two agentspecs (`run_mode=batch`
   and `run_mode=interactive`), compared in the UI and the reports
2. `evals/`: the evals of the catalogue, and a benchmark graded on this machine (no account)
3. `publish_example.py`: a benchmark published, a package of its launches, and its leaderboard
4. `shared_accounting.py`: a benchmark played by people, one accounting agent shared by the owner of a
   pharmacy group with two pharmacists, each limited to the invoices of their own company
5. `inspect/`, `harbor/`, `harbor-docker/`: external frameworks imported as benchmarks

The batch and interactive targets are `make <batch|interactive>-<cloudagent|localagent|synthetic>-<cloudplane|localplane>`:
the mode, where the agent runs (a pool of Datalayer sandboxes, an `agent-runtimes` server on your
machine, or no agent at all), and which plane the results go to (the Datalayer services, or a
`plane local` on your machine).

```bash
cd benchmarks
make help
make evals-ls                        # the evals of the catalogue (offline)
make evals-evaluate                  # grade a benchmark on this machine (offline)
make batch-synthetic-cloudplane
make batch-cloudagent-cloudplane
make interactive-cloudagent-cloudplane
make shared-accounting-rehearse      # its offline cases, no account and no model
```

## CLI

Datalayer supports remote code execution through the CLI and integrates with managed runtimes and Ray workflows.

See [CLI docs](https://datalayer.ai/docs) and the [Ray examples](https://github.com/datalayer/examples/tree/main/ray) for end-to-end commands.

<details>

<summary><i>CLI Remote Execution</i></summary>

<img alt="CLI remote execution" src="https://images.datalayer.io/examples/CLI.png" width="800" />

</details>

<details>

<summary><i>Sharing State between Notebook and CLI</i></summary>

<img alt="Remote Notebook Execution" src="https://images.datalayer.io/examples/SharingState.png" width="800" />

When using the same Kernel, variables defined in a notebook can be reused in the CLI and vice versa.

</details>

## JupyterLab

```
jupyter lab
```

You can run existing notebooks as-is, then attach local or remote runtimes from JupyterLab.

<img alt="Notebook remote execution" src="https://images.datalayer.io/examples/user-flow-1.png" width="900" />

Datalayer supports **cell-specific runtimes** so you can run specific cells on different compute targets.

This lets you optimize cost and performance, for example by using local CPU for data prep and remote GPU for intensive cells.

<details>

<summary><i>Cell runtime execution</i></summary>

<img alt="Cell Runtime Execution" src="https://assets.datalayer.tech/examples/cell-picker.gif" width="800" />

The remote runtime is used only for the duration of selected cell computation.

</details>

