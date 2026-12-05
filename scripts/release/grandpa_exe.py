"""What Grandpa.exe runs: the desktop app, or a command if one is given.

Double-clicking Grandpa.exe opens the app window. ``Grandpa.exe doctor`` and
other commands work too, from a terminal.
"""

import sys

from grandpa.frontend.cli import main

if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv.append("app")
    main()
