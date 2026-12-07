from typing import Callable

from textual import widgets


class Dropdown(widgets.Select[str]):
    """A dropdown of options; each option picked is passed to on_select."""

    def __init__(
        self, options: list[str], placeholder: str, on_select: Callable[[str], None]
    ) -> None:
        labelled_options = [(option, option) for option in options]
        super().__init__(labelled_options, prompt=placeholder)
        self._on_select = on_select

    def on_select_changed(self, changed: widgets.Select.Changed) -> None:
        # The first row of the dropdown is the placeholder, which is not an option.
        if self.is_blank():
            return
        option = str(changed.value)
        self._on_select(option)
