"""``python -m pare``: the same CLI as the ``pare`` console script."""

import sys

from pare.cli.main import main

if __name__ == "__main__":
    sys.exit(main())
