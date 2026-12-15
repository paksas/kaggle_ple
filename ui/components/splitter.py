from typing import Literal

from textual import events
from textual import widget


class Splitter(widget.Widget):
    """A bar between two panels: dragging it sizes the panel after it, and the panel before it
    takes what is left."""

    DEFAULT_CSS = """
    Splitter { background: $panel; }
    Splitter:hover { background: $accent; }
    Splitter.-horizontal { width: 1fr; height: 1; }
    Splitter.-vertical { width: 1; height: 1fr; }
    """

    def __init__(
        self, sized_panel: widget.Widget, orientation: Literal["horizontal", "vertical"]
    ) -> None:
        super().__init__(classes=f"-{orientation}")
        self._sized_panel = sized_panel
        self._orientation = orientation

    def render(self) -> str:
        # A widget with nothing to render shows its own name; the bar is only its color.
        return ""

    def on_mouse_down(self) -> None:
        self.capture_mouse()

    def on_mouse_up(self) -> None:
        self.release_mouse()

    def on_mouse_move(self, moved: events.MouseMove) -> None:
        # Only a drag that started on the bar sizes the panel.
        if self.app.mouse_captured is not self:
            return
        # A bordered panel needs a cell on each side for its border and one to show anything in.
        smallest_size = 3
        panel_region = self._sized_panel.region
        # The bar goes where the mouse is, and the panel starts right after it.
        if self._orientation == "horizontal":
            panel_height = panel_region.bottom - moved.screen_y - 1
            self._sized_panel.styles.height = max(panel_height, smallest_size)
        else:
            panel_width = panel_region.right - moved.screen_x - 1
            self._sized_panel.styles.width = max(panel_width, smallest_size)
