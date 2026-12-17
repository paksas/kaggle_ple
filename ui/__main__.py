"""`python -m ui` runs a dev task and shows its logs; `python -m ui runs/<name>` shows an earlier
run's, and with `--resume` goes on with it."""

import argparse
import asyncio
import pathlib

from harness import logger
from ui import app_core
from ui import components
from ui import controllers


async def main(args: argparse.Namespace) -> None:
    main_file = pathlib.Path(__file__)
    main_file_absolute = main_file.resolve()
    repository = main_file_absolute.parent.parent

    state = components.LogsState()
    ui_root = components.HarnessUI(display_state=state)
    task_app = app_core.HarnessApp(ui=ui_root)

    agent_log_controller = controllers.AgentLogController(
        ui_root.logs_view.agents_tree, ui_root.logs_view.agent_log, display_state=state
    )
    logs_controller = controllers.LogsController(ui_root, agent_log_controller)

    # The harness writes its logs to the logger's folder in the folder it works in.
    logs_monitor = controllers.FolderChangeMonitor(on_changed=logs_controller.show_logs)
    task_app.add_timer(logs_monitor, seconds=1)

    tasks_controller = controllers.TasksController(
        ui_root.tasks_tree,
        ui_root.logs_view.agent_log,
        ui_root.logs_view.prerequisites_table,
        ui_root.logs_view.outcomes_table,
        agent_log_controller,
    )
    agent_log_controller.set_on_agent_selected(tasks_controller.hide_connectors)
    tasks_monitor = controllers.FolderChangeMonitor(
        on_changed=tasks_controller.start_showing_tasks
    )
    task_app.add_timer(tasks_monitor, seconds=1)

    run_task = args.log_folder is None or args.resume
    if run_task:
        session_controller = controllers.SessionController(ui_root.session_ui, repository)
        session_controller.add_on_log_folder_set(logs_controller.set_log_folder)
        session_controller.add_on_log_folder_set(logs_monitor.set_folder)
        session_controller.add_on_log_folder_set(tasks_controller.set_log_folder)
        session_controller.add_on_log_folder_set(tasks_monitor.set_folder)
        session_controller.add_on_run_changed(logs_controller.set_run_started)
        task_app.add_controller(session_controller)
        if args.resume:
            session_controller.resume_task(args.log_folder.name)
    else:
        logger.set_log_folder(args.log_folder.name)
        log_folder = logger.root_dir()
        logs_controller.set_log_folder(log_folder)
        logs_monitor.set_folder(log_folder)
        tasks_controller.set_log_folder(log_folder)
        tasks_monitor.set_folder(log_folder)

    await task_app.run_async()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "log_folder", nargs="?", type=pathlib.Path, default=None, help="an earlier run: runs/<name>"
    )
    parser.add_argument("--resume", action="store_true", help="go on with the run in log_folder")
    args = parser.parse_args()
    if args.resume and args.log_folder is None:
        parser.error("--resume needs the folder of the run to go on with")

    running = main(args)
    asyncio.run(running)
