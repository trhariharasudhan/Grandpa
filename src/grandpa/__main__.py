"""Allow ``python -m grandpa`` to run the Grandpa CLI.

Same entry point as the ``grandpa`` console script and ``python -m grandpa.frontend.cli``.
"""

from grandpa.frontend.cli import main

if __name__ == "__main__":
    main()
