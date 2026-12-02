# Paths: the competition kit (git clone https://github.com/google-research/ple)
# and the dev tasks you downloaded from Hugging Face.
KIT      ?= ../ple-kit
TASKS    ?= ../ple/tasks
ENV_FILE ?= $(CURDIR)/local.env
ENTRY    := $(CURDIR)

KIT_RUN  = cd $(KIT) && uv run python

.PHONY: check up task dev artifacts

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
