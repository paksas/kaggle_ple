"""Entry point: serves `solve` over the PLE serve protocol on $PORT.

Started as a plain script (`python eval/serve.py`), the same way the kit's
samples start theirs. It puts the repository root on the import path itself, so
the `eval` and `harness` folders import from any working directory.
"""

import argparse
import functools
import os
import pathlib
import sys

SERVE_FILE = pathlib.Path(__file__)
SERVE_FILE_ABSOLUTE = SERVE_FILE.resolve()
REPOSITORY_ROOT = SERVE_FILE_ABSOLUTE.parent.parent
REPOSITORY_ROOT_PATH = str(REPOSITORY_ROOT)
sys.path.insert(0, REPOSITORY_ROOT_PATH)

# pylint: disable=wrong-import-position
from eval import taskbridge  # noqa: E402
from harness import logger  # noqa: E402
from harness import harness  # noqa: E402
from harness import models  # noqa: E402
from harness import project  # noqa: E402
from harness import tasks  # noqa: E402


async def solve(session: taskbridge.Session, resumed: bool) -> str:
    model_id = os.environ.get("MODEL_NAME", "claude-haiku-5-5")
    reasoning_effort = os.environ.get("REASONING_EFFORT", "medium")
    max_output_tokens = int(os.environ.get("MAX_OUTPUT_TOKENS", "64000"))
    claude = models.ClaudeModel(
        model=model_id, effort=reasoning_effort, max_output_tokens=max_output_tokens
    )

    session_logs = logger.LogManager()
    session_logger = session_logs.new_logger(log_name="session")
    try:
        if resumed:
            task_project = project.Project.deserialize("project")
        else:
            task_project = project.Project(goal=session.instruction)
            goal_task = tasks.Task(
                id="goal",
                description=session.instruction,
                assignee="worker",
                prerequisites=[],
                expected_outcomes=[],
                status=tasks.TaskStatus.FAILED,
                error="The goal is not broken down into tasks yet.",
            )
            task_project.task_tree.add_node(goal_task)
            task_project.serialize("project")
        return await harness.harness_loop(session, task_project, claude)
    except Exception as e:
        session_logger.exception("Agent loop error: %r",e)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--log_name", default=None)
    parser.add_argument("--resumed", action="store_true", help="go on with the run in --log_name")
    args = parser.parse_args()
    logger.set_log_folder(args.log_name)
    taskbridge.run(functools.partial(solve, resumed=args.resumed))
