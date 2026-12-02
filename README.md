# kaggle-pla

Agent harness for Google's [Physical-Engineering's Last Exam](https://www.kaggle.com/competitions/physical-engineerings-last-exam) competition, running Claude Opus 5.5.

## Layout

| File | What it does |
|---|---|
| `submission.yaml` | Model (`google-cloud/claude-opus-5-5`), install and serve commands |
| `serve.py` | Entry point: serves `harness.solve` on `$PORT` |
| `harness.py` | Agent loop: calls the model, runs its tool calls, handles retries, context and time |
| `tools.py` | Tools the model can call: `bash`, `read_file`, `write_file`, `view_image` |
| `prompts.py` | System prompt and loop messages |
| `taskbridge.py` | Serve-protocol plumbing, copied unchanged from the kit |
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
