"""Parser construction, logging setup and entry point."""
import argparse
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from dotenv import load_dotenv

from .base import EXIT_FAILED
from .certificates import CertificateCommands
from .requests import RequestCommands
from .tasks import TaskCommands

load_dotenv()

CATEGORIES = [TaskCommands(), CertificateCommands(), RequestCommands()]


def setup_logging(config, verbose: bool):
    """Console + rotating cli.log. Per-task files are handled by get_task_logger."""
    handlers = [
        RotatingFileHandler(
            os.path.join(config.LOGS_DIR, "cli.log"),
            maxBytes=config.LOG_MAX_BYTES,
            backupCount=config.LOG_BACKUP_COUNT,
            encoding="utf-8",
        ),
        logging.StreamHandler(sys.stderr),
    ]
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=handlers,
    )


def build_parser():
    parser = argparse.ArgumentParser(prog="certbuddy", description="CertBuddy command line interface")
    parser.add_argument("-v", "--verbose", action="store_true", help="enable debug logging")
    groups = parser.add_subparsers(dest="group", required=True)
    for category in CATEGORIES:
        category.register(groups)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    from utils import Config
    config = Config()
    setup_logging(config, args.verbose)
    try:
        return args.func(args, config)
    except Exception as e:
        logging.getLogger("CLI").error(e, exc_info=args.verbose)
        print(f"Error: {e}", file=sys.stderr)
        return EXIT_FAILED
