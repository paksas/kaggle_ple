from eval import taskbridge


class Timer:
    def __init__(self, session: taskbridge.Session, final_summary_seconds: float) -> None:
        self._session = session
        self._final_summary_seconds = final_summary_seconds

    def has_time_left(self) -> float:
        seconds_left_or_untimed = self._session.time_left()
        return seconds_left_or_untimed is None or seconds_left_or_untimed > self._final_summary_seconds

