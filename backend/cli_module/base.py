"""Shared constants and the base class for CLI command categories."""
import argparse

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2


class CommandCategory:
    """A group of related commands (e.g. 'tasks', 'certificates').

    Subclasses set `name` and `help`, implement `register` to add their
    subcommands, and expose handlers with the signature `(args, config) -> int`.
    """

    name: str = ""
    help: str = ""

    def register(self, groups) -> None:
        subparsers = groups.add_parser(self.name, help=self.help).add_subparsers(dest="command", required=True)
        self.add_commands(subparsers)

    def add_commands(self, subparsers: "argparse._SubParsersAction") -> None:
        raise NotImplementedError
