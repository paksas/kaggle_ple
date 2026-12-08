# The entry the kit builds is the repository root, where this file lives. Every
# path is worked out from this file's own location, so the targets behave the
# same from any directory.
ENTRY    := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))

# Paths: the competition kit (git clone https://github.com/google-research/ple)
# and the dev tasks you downloaded from Hugging Face.
KIT      ?= $(abspath $(ENTRY)/../ple-kit)
TASKS    ?= $(abspath $(ENTRY)/../ple/tasks)
ENV_FILE ?= $(ENTRY)/local.env

KIT_RUN  = cd $(KIT) && uv run python

# Docker Desktop on a Mac cannot load the firewall rules Harbor uses to cut a
# task's internet, so Harbor refuses every dev task as downloaded. The debugger
# (.vscode/launch.json) runs these copies instead, which do not ask for it.
DEBUG_TASKS ?= $(ENTRY)/debug-tasks

.PHONY: check up task dev artifacts debug-tasks ui

# `make ui <log folder>`: make reads the folder as a second goal, so it is handed to the ui
# and make is given nothing to do for it.
ifeq (ui,$(firstword $(MAKECMDGOALS)))
UI_LOG_FOLDER := $(wordlist 2,2,$(MAKECMDGOALS))
ifneq (,$(UI_LOG_FOLDER))
.PHONY: $(UI_LOG_FOLDER)
$(UI_LOG_FOLDER):
	@:
endif
endif

check:  ## build, smoke-test and validate the entry
	$(KIT_RUN) -m kit check $(ENTRY) --env-file $(ENV_FILE)

up:  ## start the harness in its container and print its ws:// address
	$(KIT_RUN) -m kit up $(ENTRY) --env-file $(ENV_FILE)

task:  ## run and grade some dev tasks: make task T=data-hall-mep-routing[,other]
	$(KIT_RUN) eval/run.py $(ENTRY) --env-file $(ENV_FILE) --tasks-dir $(TASKS) --tasks $(T) --no-export

dev:  ## run all 29 dev tasks and export artifacts/ for submission
	$(KIT_RUN) eval/run.py $(ENTRY) --env-file $(ENV_FILE) --tasks-dir $(TASKS)

artifacts:  ## validate the committed artifacts/
	$(KIT_RUN) -m kit artifacts $(ENTRY)

ui:  ## run a dev task picked in the ui and watch it; or view an earlier run: make ui runs/<folder>
	cd $(ENTRY) && uv run --env-file $(ENV_FILE) python -m ui $(if $(UI_LOG_FOLDER),--log_folder $(notdir $(patsubst %/,%,$(UI_LOG_FOLDER))))

debug-tasks:  ## Mac only: copy the checks-graded dev tasks to debug-tasks/ with internet left on
	mkdir -p $(DEBUG_TASKS)
	grep -l '^grading = "checks"$$' $(TASKS)/*/task.toml | xargs -n1 dirname | xargs -I{} cp -Rc {} $(DEBUG_TASKS)/
	sed -i '' 's/^network_mode = "no-network"$$/network_mode = "public"/' $(DEBUG_TASKS)/*/task.toml
