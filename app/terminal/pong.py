#!/usr/bin/env python3
"""Play Pong from a terminal, against people who play in their browser.

    python3 pong.py            the copy of the site on this computer
    python3 pong.py --live     the public one
    python3 pong.py --help     everything else

It needs Python 3.9 or newer, and nothing to install.
"""

import sys

if sys.version_info < (3, 9):
    sys.exit("Pong needs Python 3.9 or newer.")

from pong_terminal.app import main

if __name__ == "__main__":
    main()
