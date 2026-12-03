"""``python -m grandpa.frontend.cli``: the same command line as ``grandpa``.

The background server (``grandpa start``) and the Windows start-up entry
launch Grandpa this way.
"""

from grandpa.frontend.cli import main

if __name__ == "__main__":
    main()
