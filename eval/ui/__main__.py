"""`make ui` runs a dev task and shows its logs; `make ui <log folder>` shows an earlier run's."""

import argparse
import asyncio
import datetime
import pathlib

from eval.ui import app_core
from eval.ui import components
from eval.ui import controllers
from harness import logger


async def main(args: argparse.Namespace) -> None:
    main_file = pathlib.Path(__file__)
    main_file_absolute = main_file.resolve()
    repository = main_file_absolute.parent.parent.parent
    # Without logs to show, a task is run and the logs are its own.
    run_task = args.logs is None
    if run_task:
        started = datetime.datetime.now()
        log_folder = repository / "logs" / f"{started:%Y%m%d-%H%M%S}"
    else:
        log_folder = args.logs

    state = components.LogsState.load(log_folder)
    ui_root = components.HarnessUI(display_state=state)
    task_app = app_core.HarnessApp(ui=ui_root)
    task_app.title = str(log_folder)

    agent_log_controller = controllers.AgentLogController(
        ui_root.logs_view.agents_tree, ui_root.logs_view.agent_log, display_state=state
    )

    def reload_logs() -> None:
        reloaded_state = components.LogsState.load(log_folder)
        ui_root.set_display_state(reloaded_state)
        agent_log_controller.set_display_state(reloaded_state)

    # The harness writes its logs to the logger's folder in the folder it works in.
    logs_monitor = controllers.FolderChangeMonitor(
        folder=log_folder / logger.LOGS_FOLDER, on_changed=reload_logs
    )
    task_app.add_timer(logs_monitor, seconds=1)

    if run_task:
        session_controller = controllers.SessionController(
            ui_root.session_ui, repository, log_folder
        )
        task_app.add_controller(session_controller)

    await task_app.run_async()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--logs", type=pathlib.Path)
    args = parser.parse_args()

    running = main(args)
    asyncio.run(running)
