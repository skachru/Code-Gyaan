"""Lets `python -m orion_agent <command>` run the orion command-line tool."""

import sys

from orion_agent.cli import main

sys.exit(main())
