"""CertBuddy command line interface.

Usage (from the backend directory):
    python cli.py tasks list
    python cli.py tasks run <task name | all>
    python cli.py certificates expired [--active-only] [--json]
    python cli.py certificates renew <certificate id>
"""
import argparse
import datetime
import json
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from dotenv import load_dotenv

load_dotenv()

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2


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


def build_scheduler(config):
    from engine.tasks.Scheduler import Scheduler
    scheduler = Scheduler()
    scheduler.init_tasks(config)
    return scheduler


def cmd_tasks_list(args, config):
    scheduler = build_scheduler(config)
    for task in scheduler.tasks:
        print(f"{task['name']}\t{task['schedule']}")
    return EXIT_OK


def cmd_tasks_run(args, config):
    scheduler = build_scheduler(config)
    known = {t["name"].lower(): t["name"] for t in scheduler.tasks}
    if args.name.lower() == "all":
        names = [t["name"] for t in scheduler.tasks]
    elif args.name.lower() in known:
        names = [known[args.name.lower()]]
    else:
        print(f"Unknown task '{args.name}'. Available tasks: {', '.join(known.values())}, all", file=sys.stderr)
        return EXIT_USAGE

    exit_code = EXIT_OK
    for name in names:
        print(f"Running task {name}...")
        if scheduler.run_task(name):
            print(f"Task {name} finished")
        else:
            print(f"Task {name} failed, see the task log in {os.path.join(config.LOGS_DIR, 'tasks')}", file=sys.stderr)
            exit_code = EXIT_FAILED
    return exit_code


def cmd_certificates_expired(args, config):
    from helpers.DataBackend import getMasterBackendClient
    backend = getMasterBackendClient()
    query = {"expires_at": {"_lte": datetime.datetime.now().isoformat()}}
    if args.active_only:
        query["is_active"] = True
    certs = backend.search(
        "certificates",
        query,
        fields=["id", "common_name", "issued_to", "expires_at", "is_active", "can_renew"],
    )
    certs = sorted(certs, key=lambda c: c.get("expires_at") or "")

    if args.json:
        print(json.dumps(certs, indent=2, default=str))
        return EXIT_OK
    if not certs:
        print("No expired certificates found")
        return EXIT_OK
    print(f"{'ID':<38}{'COMMON NAME':<40}{'EXPIRED AT':<28}{'ACTIVE':<8}RENEWABLE")
    for c in certs:
        print(
            f"{str(c.get('id')):<38}{str(c.get('common_name')):<40}{str(c.get('expires_at')):<28}"
            f"{str(bool(c.get('is_active'))):<8}{bool(c.get('can_renew', True))}"
        )
    return EXIT_OK


def cmd_certificates_renew(args, config):
    from engine.CertificateRequester import CertificateRequester
    from helpers.TaskLogging import get_task_logger

    logger = get_task_logger("Certificate_Renewal_Task")
    requester = CertificateRequester()
    try:
        logger.info(f"CLI: renewing certificate {args.id}")
        thread_id = requester.renew_certificate(args.id)
        print(f"Renewal started for certificate {args.id} (thread {thread_id}), waiting...")
        requester.wait_for_request(thread_id)
    except Exception as e:
        logger.error(f"CLI: renewal of certificate {args.id} failed: {e}")
        print(f"Renewal failed: {e}", file=sys.stderr)
        return EXIT_FAILED

    # The worker thread records its outcome in the request, so check it.
    from helpers.DataBackend import getMasterBackendClient
    backend = getMasterBackendClient()
    request_id = requester.get_request_status(thread_id).get("request_id")
    request = backend.get_item("certificate_request", request_id) if request_id else {}
    status = request.get("status")
    if status == "issued":
        print(f"Certificate {args.id} renewed (new certificate: {request.get('certificate')})")
        return EXIT_OK
    error = (request.get("config") or {}).get("error")
    print(f"Renewal did not complete (status: {status}){': ' + error if error else ''}", file=sys.stderr)
    return EXIT_FAILED


def build_parser():
    parser = argparse.ArgumentParser(prog="certbuddy", description="CertBuddy command line interface")
    parser.add_argument("-v", "--verbose", action="store_true", help="enable debug logging")
    groups = parser.add_subparsers(dest="group", required=True)

    tasks = groups.add_parser("tasks", help="scheduler tasks").add_subparsers(dest="command", required=True)
    tasks.add_parser("list", help="list the scheduler tasks").set_defaults(func=cmd_tasks_list)
    run = tasks.add_parser("run", help="run a scheduler task now")
    run.add_argument("name", help="task name (see 'tasks list') or 'all'")
    run.set_defaults(func=cmd_tasks_run)

    certs = groups.add_parser("certificates", help="certificates").add_subparsers(dest="command", required=True)
    expired = certs.add_parser("expired", help="list expired certificates")
    expired.add_argument("--active-only", action="store_true", help="only certificates still marked active")
    expired.add_argument("--json", action="store_true", help="output JSON")
    expired.set_defaults(func=cmd_certificates_expired)
    renew = certs.add_parser("renew", help="renew a certificate by ID")
    renew.add_argument("id", help="certificate ID")
    renew.set_defaults(func=cmd_certificates_renew)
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


if __name__ == "__main__":
    sys.exit(main())
