"""Lets `python -m codegyaan_agent <command>` run the codegyaan command-line tool."""

import sys

from codegyaan_agent.cli import main

sys.exit(main())
