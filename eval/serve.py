"""Entry point: serves `harness.solve` over the PLE serve protocol on $PORT.

Started as a plain script (`python eval/serve.py`), the same way the kit's
samples start theirs. It puts the repository root on the import path itself, so
the `eval` and `harness` folders import from any working directory.
"""

import argparse
import pathlib
import sys

SERVE_FILE = pathlib.Path(__file__)
SERVE_FILE_ABSOLUTE = SERVE_FILE.resolve()
REPOSITORY_ROOT = SERVE_FILE_ABSOLUTE.parent.parent
REPOSITORY_ROOT_PATH = str(REPOSITORY_ROOT)
sys.path.insert(0, REPOSITORY_ROOT_PATH)

# pylint: disable=wrong-import-position
from eval import taskbridge  # noqa: E402
from harness import logger  # noqa: E402
from harness.harness import solve  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--log_name", default=None)
    args = parser.parse_args()
    logger.set_log_folder(args.log_name)
    taskbridge.run(solve)
