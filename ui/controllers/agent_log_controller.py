from ui import components


class AgentLogController:
    """Has the agent log show the log of the agent selected in the agents tree."""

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
        agents_tree.set_on_agent_selected(self._set_agent_selected)

    def set_display_state(self, display_state: components.LogsState) -> None:
        """The logs as they are now: what the selected agent's log has grown by is shown too."""
        self._display_state = display_state
        self._show_selected_log()

    def deselect_agent(self) -> None:
        """The agent log is given to something else to show, until an agent is selected again."""
        self._selected_agent_name = None

    def _set_agent_selected(self, agent_name: str) -> None:
        self._selected_agent_name = agent_name
        self._show_selected_log()

    def _show_selected_log(self) -> None:
        for agent in self._display_state.agent_logs:
            if agent.name == self._selected_agent_name:
                # The log of an agent is what it logged on its tasks, one after the other.
                task_texts = [task_log.text for task_log in agent.task_logs]
                agent_text = "".join(task_texts)
                self._agent_log.set_log(agent.name, agent_text)
