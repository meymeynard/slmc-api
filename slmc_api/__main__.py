"""Module entrypoint for `python3 -m slmc_api`."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
