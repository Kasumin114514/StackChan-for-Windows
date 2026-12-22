"""Keep Python tool storage inside the StackChan project."""

import os
import sys
from pathlib import Path


def bind_directory(name, directory):
    current = os.environ.get(name)
    if current:
        path = Path(current)
        # The firmware build uses a short drive alias for the same directory.
        if path.is_absolute() and path.resolve() == directory.resolve():
            return
    os.environ[name] = str(directory)


core = Path(sys.prefix).parent / ".platformio"
bind_directory("PLATFORMIO_CORE_DIR", core)
bind_directory("PIP_CACHE_DIR", core / ".cache" / "pip")
