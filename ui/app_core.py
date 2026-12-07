import abc
import time

from textual import app
from textual import widget


class Timer(abc.ABC):

    @abc.abstractmethod
    def tick(self) -> None:
        """Called each time the timer's seconds have passed."""


class Controller(abc.ABC):

    @abc.abstractmethod
    def tick(self) -> None:
        """Called on every loop of the app."""

    @abc.abstractmethod
    def stop(self) -> None:
        """Called once, when the app is closed."""


class HarnessApp(app.App[None]):
    """Shows a ui and, while it is shown, ticks the timers and the controllers added to it."""

    BINDINGS = [("q", "quit", "quit")]
    # Textual gives the keys to a part of the ui before all of it is on the screen.
    AUTO_FOCUS = None

    def __init__(self, ui: widget.Widget) -> None:
        super().__init__()
        self._ui = ui
        # Each timer with its seconds and the time of its next tick. Textual keeps timers of its own
        # in _timers, and its event loop in _loop.
        self._added_timers: list[tuple[Timer, float, float]] = []
        self._controllers: list[Controller] = []

    def add_timer(self, timer: Timer, seconds: float) -> None:
        # A timer ticks first on the next loop.
        now = time.monotonic()
        self._added_timers.append((timer, seconds, now))

    def add_controller(self, controller: Controller) -> None:
        self._controllers.append(controller)

    def compose(self) -> app.ComposeResult:
        # Textual calls this once, and draws the ui again by itself whenever what it shows changes.
        yield self._ui

    def on_mount(self) -> None:
        # Textual has no main loop to add to: this interval is the loop.
        self.set_interval(0.1, self._tick_all)

    def on_ready(self) -> None:
        # All of the ui is on the screen: the keys go to its first part that takes them.
        self.screen.focus_next()

    def _tick_all(self) -> None:
        self._tick_timers()
        self._tick_controllers()

    def _tick_timers(self) -> None:
        now = time.monotonic()
        for index, (timer, seconds, next_tick) in enumerate(self._added_timers):
            if now >= next_tick:
                timer.tick()
                self._added_timers[index] = (timer, seconds, now + seconds)

    def _tick_controllers(self) -> None:
        for controller in self._controllers:
            controller.tick()

    def on_unmount(self) -> None:
        for controller in self._controllers:
            controller.stop()
