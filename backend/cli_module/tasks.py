"""Scheduler task commands."""
import os
import subprocess
import sys

from .base import CommandCategory, EXIT_OK, EXIT_FAILED, EXIT_USAGE


class TaskCommands(CommandCategory):
    name = "tasks"
    help = "scheduler tasks"

    def add_commands(self, subparsers):
        subparsers.add_parser("list", help="list the scheduler tasks").set_defaults(func=self.list)
        run = subparsers.add_parser("run", help="run a scheduler task now")
        run.add_argument("name", help="task name (see 'tasks list') or 'all'")
        run.set_defaults(func=self.run)
        renew = subparsers.add_parser("renew", help="dispatch the certificate renewal task")
        renew.add_argument("--detach", action="store_true", help="start it in the background and return immediately")
        renew.set_defaults(func=self.renew)

    @staticmethod
    def _build_scheduler(config):
        from engine.tasks.Scheduler import Scheduler
        scheduler = Scheduler()
        scheduler.init_tasks(config)
        return scheduler

    def list(self, args, config):
        scheduler = self._build_scheduler(config)
        for task in scheduler.tasks:
            print(f"{task['name']}\t{task['schedule']}")
        return EXIT_OK

    def run(self, args, config):
        scheduler = self._build_scheduler(config)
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

    RENEWAL_TASK = "Certificate_Renewal_Task"

    def renew(self, args, config):
        if args.detach:
            process = subprocess.Popen(
                [sys.executable, os.path.abspath(sys.argv[0]), "tasks", "run", self.RENEWAL_TASK],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            print(f"Renewal task dispatched in background (pid {process.pid}). "
                  f"Follow it with 'requests processing'")
            return EXIT_OK
        args.name = self.RENEWAL_TASK
        return self.run(args, config)
