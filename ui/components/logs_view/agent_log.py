from textual import widgets


class AgentLog(widgets.TextArea):
    """The log of one agent."""

    def __init__(self) -> None:
        super().__init__(read_only=True)
        self._shown_text = ""

    def set_log(self, title: str, log_text: str) -> None:
        """Shows the log under the title; of a log that has only grown, only what it grew by."""
        self.border_title = title
        # Another agent's log, or one that changed before its end, replaces what is shown.
        if not log_text.startswith(self._shown_text):
            self.load_text("")
            self._shown_text = ""
        shown_length = len(self._shown_text)
        new_text = log_text[shown_length:]
        if not new_text:
            return
        # The view follows a text that grows only while its end is in view.
        at_end = self.is_vertical_scroll_end
        self.insert(new_text, self.document.end)
        self._shown_text = log_text
        if at_end:
            self.scroll_end(animate=False)
