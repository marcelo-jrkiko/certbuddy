"""CertBuddy command line interface entry point.

Usage (from the backend directory):
    python cli.py tasks list
    python cli.py tasks run <task name | all>
    python cli.py certificates expired [--active-only] [--json]
    python cli.py certificates renew <certificate id>
    python cli.py tasks renew [--detach]
    python cli.py requests processing [--json]

Commands live in the cli_module package, one class per category.
"""
import sys

from cli_module import main

if __name__ == "__main__":
    sys.exit(main())
