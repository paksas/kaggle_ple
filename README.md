# kaggle-pla

Agent harness for Google's [Physical-Engineering's Last Exam](https://www.kaggle.com/competitions/physical-engineerings-last-exam) competition, running Claude Opus 5.5.

## Layout

`harness/` is the agent itself: the loop, its tools and its prompts. `eval/` is everything around it: the entry point and the protocol the evaluator speaks. The files at the root describe the entry to the kit and hold the commands for running it.

| File | What it does |
|---|---|
| `harness/harness.py` | `solve`, the agent loop: gets the evaluator's task, calls the model, runs the tool calls it asks for, returns the final message |
| `harness/models/claude.py` | `ClaudeModel.complete`: one call to Claude with a prompt and a list of tools; returns the reply's text and its tool calls |
| `harness/tools/` | Tools the model can call, one class per tool: `TaskBash`, `ReadTaskFilesystem`, `WriteTaskFilesystem` |
| `harness/prompts.py` | The prompt a task starts with, and what the loop tells the model on the way |
| `eval/serve.py` | Entry point: serves `harness.solve` on `$PORT` |
| `eval/taskbridge.py` | Serve-protocol plumbing, copied unchanged from the kit |
| `submission.yaml` | Model (`google-cloud/claude-opus-5-5`), install and serve commands. The kit requires it at the root |
| `requirements.txt` | Pinned packages the `install` command puts in the harness container |
| `pyproject.toml` | The same pins for a local `uv sync` |
| `Makefile` | Commands that build, check and grade the entry with the kit |
| `local.env` | Keys for local runs (git-ignored; copy from `local.env.example`) |
| `artifacts/` | Dev-set outputs from `make dev` (committed with the submission) |

## Setup

```bash
git clone https://github.com/google-research/ple ../ple-kit
uv tool install harbor==0.20.0 --with websockets
cp local.env.example local.env   # fill in a model key
```

Dev tasks are expected in `../ple/tasks` (Hugging Face download). Override with `make ... TASKS=<dir>`.

## Commands

```bash
make check                          # build + smoke test + validation
make task T=data-hall-mep-routing   # run and grade one dev task
make dev                            # all 29 dev tasks, writes artifacts/
make artifacts                      # validate artifacts/
```

Before submitting, set `model_api` back to `google-cloud/claude-opus-5-5`, commit code and `artifacts/` together, and confirm `make check` prints `ready to submit`.
