
class TaskBash:
    def __init__(self, session):
        self._session = session

    async def __call__(self, command: str, timeout_sec: int = 120) -> str:
        """Run a bash command in the task container and return its exit code and output.

        Args:
            command: the command to run
            timeout_sec: time limit in seconds (default 120, max 600)
        """
        stated_limit = self._session.limits.get("exec_timeout_sec")
        limit_sec = int(stated_limit or 600)
        asked_sec = int(timeout_sec or 120)
        capped_sec = min(asked_sec, limit_sec)
        allowed_sec = max(1, capped_sec)
        result = await self._session.exec(command, timeout_sec=allowed_sec)
        timed_out = result.get("timed_out")
        note = " (timed out)" if timed_out else ""
        report = f"exit code {result['exit_code']}{note}\n{result['output']}"
        return report
