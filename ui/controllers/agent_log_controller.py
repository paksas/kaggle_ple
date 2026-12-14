from ui import components


class AgentLogController:
    """Has the agent log show what is selected in the agents tree: an agent's log, or one task's."""

    def __init__(
        self,
        agents_tree: components.AgentsTree,
        agent_log: components.AgentLog,
        display_state: components.LogsState,
    ) -> None:
        self._agent_log = agent_log
        self._display_state = display_state
        # No agent is selected before the agents tree has one.
        self._selected_agent_name: str | None = None
        # With an agent selected and no task, the logs of all its tasks are shown.
        self._selected_task_id: str | None = None
        agents_tree.set_on_agent_selected(self._set_agent_selected)
        agents_tree.set_on_task_log_selected(self._set_task_log_selected)

    def set_display_state(self, display_state: components.LogsState) -> None:
        """The logs as they are now: what the selected agent's log has grown by is shown too."""
        self._display_state = display_state
        self._show_selected_log()

    def deselect_agent(self) -> None:
        """The agent log is given to something else to show, until an agent is selected again."""
        self._selected_agent_name = None

    def _set_agent_selected(self, agent_name: str) -> None:
        self._selected_agent_name = agent_name
        self._selected_task_id = None
        self._show_selected_log()

    def _set_task_log_selected(self, agent_name: str, task_id: str) -> None:
        self._selected_agent_name = agent_name
        self._selected_task_id = task_id
        self._show_selected_log()

    def _show_selected_log(self) -> None:
        for agent in self._display_state.agent_logs:
            if agent.name == self._selected_agent_name:
                title = agent.name
                task_logs = agent.task_logs
                if self._selected_task_id is not None:
                    title = f"{agent.name} {self._selected_task_id}"
                    task_logs = [
                        task_log
                        for task_log in agent.task_logs
                        if task_log.task_id == self._selected_task_id
                    ]
                # The log of an agent is what it logged on its tasks, one after the other.
                task_texts = [task_log.text for task_log in task_logs]
                shown_text = "".join(task_texts)
                self._agent_log.set_log(title, shown_text)
