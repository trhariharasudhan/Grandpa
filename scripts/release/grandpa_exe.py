"""What Grandpa.exe and grandpa-cli.exe run.

Grandpa.exe (no console): double-click opens the app window.
grandpa-cli.exe (console, `grandpa` on PATH): the terminal chat, or any
command given, e.g. `grandpa model setup --yes`.
"""

import sys
from pathlib import Path

from grandpa.frontend.cli import main

if __name__ == "__main__":
    terminal = Path(sys.executable).stem.lower() == "grandpa-cli"
    if len(sys.argv) == 1 and not terminal:
        sys.argv.append("app")
    main()
