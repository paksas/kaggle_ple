# kaggle-pla

Agent harness for Google's [Physical-Engineering's Last Exam](https://www.kaggle.com/competitions/physical-engineerings-last-exam) competition, running Claude Opus 5.5.

## Layout

`harness/` is the program the competition runs. `eval/` is the tooling for running and grading it on this machine. The files at the root describe the entry to the kit.

| File | What it does |
|---|---|
| `submission.yaml` | Model (`google-cloud/claude-opus-5-5`), install and serve commands. The kit requires it at the root |
| `requirements.txt` | Pinned packages the `install` command puts in the harness container |
| `pyproject.toml` | The same pins for a local `uv sync` |
| `harness/serve.py` | Entry point: serves `harness.solve` on `$PORT` |
| `harness/harness.py` | Agent loop: calls the model, runs its tool calls, handles retries, context and time |
| `harness/tools.py` | Tools the model can call: `bash`, `read_file`, `write_file`, `view_image` |
| `harness/prompts.py` | System prompt and loop messages |
| `harness/taskbridge.py` | Serve-protocol plumbing, copied unchanged from the kit |
| `eval/Makefile` | Commands that build, check and grade the entry with the kit |
| `eval/local.env` | Keys for local runs (git-ignored; copy from `eval/local.env.example`) |
| `artifacts/` | Dev-set outputs from `make dev` (committed with the submission) |

## Setup

```bash
git clone https://github.com/google-research/ple ../ple-kit
uv tool install harbor==0.20.0 --with websockets
cp eval/local.env.example eval/local.env   # fill in a model key
```

Dev tasks are expected in `../ple/tasks` (Hugging Face download). Override with `make ... TASKS=<dir>`.

## Commands

Run these from the repository root:

```bash
make -C eval check                          # build + smoke test + validation
make -C eval task T=data-hall-mep-routing   # run and grade one dev task
make -C eval dev                            # all 29 dev tasks, writes artifacts/
make -C eval artifacts                      # validate artifacts/
```

Before submitting, set `model_api` back to `google-cloud/claude-opus-5-5`, commit code and `artifacts/` together, and confirm `make -C eval check` prints `ready to submit`.
