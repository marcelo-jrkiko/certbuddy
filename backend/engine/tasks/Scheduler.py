

import logging
import threading
import time

from flask import current_app
import schedule

from helpers.TaskLogging import get_task_logger
from engine.tasks.RenewalTask import RenewalTask
from engine.tasks.CleanupExpiredCertificatesTask import CleanupExpiredCertificatesTask
from engine.tasks.CleanupOlderRequestTask import CleanupOlderRequestsTask

class Scheduler:
    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def init_tasks(self, config):
        self.tasks = [
            {
                "name": "Certificate_Renewal_Task",
                "function": self._run_renewal_task,
                "schedule": f"every({config.RENEWAL_CHECK_INTERVAL}).hours"
            },
            {
                "name": "Cleanup_Expired_Certificates_Task",
                "function": self._run_cleanup_expired_certificates_task,
                "schedule": f"every({config.AUTO_CLEANUP_INTERVAL}).hours"
            },
            {
                "name": "Cleanup_Older_Requests_Task",
                "function": self._run_cleanup_older_requests_task,
                "schedule": f"every(24).hours"
            }
        ]

        
    
    def dispatch_renewal_now(self):
        """Run the renewal task once in a background thread, to renew expired certificates right away."""
        thread = threading.Thread(target=self._run_renewal_task, name="Initial_Certificate_Renewal", daemon=True)
        thread.start()
        self.logger.info("Dispatched initial certificate renewal task in background")
        return thread

    def run_task(self, name):
        for task in self.tasks:
            if task["name"] == name:
                return task["function"]()

    def start(self):
        # Schedule tasks
        for task in self.tasks:
            self.logger.info(f"Scheduling task: {task['name']} with schedule: {task['schedule']}")
            eval(f"schedule.{task['schedule']}.do(task['function'])")
            
        self.run_continuously()
        
    def stop(self):
        if hasattr(self, 'cease_continuous_run'):
            self.cease_continuous_run.set()
            self.logger.info("Scheduler stopped")        
    

    def run_continuously(self, interval=1):
        self.cease_continuous_run = threading.Event()
        parent = self

        class ScheduleThread(threading.Thread):
            def run(self):
                while not parent.cease_continuous_run.is_set():
                    schedule.run_pending()
                    time.sleep(interval)

        self.continuous_thread = ScheduleThread()
        self.continuous_thread.start()
        return self.cease_continuous_run
        
    def _execute(self, task_name, label, task_factory):
        """Run a task, logging to its own log file. Returns True on success."""
        logger = get_task_logger(task_name)
        try:
            logger.info(f"Running {label} task...")
            task_factory().run()
            return True
        except Exception as e:
            logger.exception(f"Error running {label} task: {e}")
            return False
    def _run_renewal_task(self):
        return self._execute("Certificate_Renewal_Task", "renewal", RenewalTask)
    def _run_cleanup_expired_certificates_task(self):
        return self._execute("Cleanup_Expired_Certificates_Task", "cleanup expired certificates", CleanupExpiredCertificatesTask)
    def _run_cleanup_older_requests_task(self):
        return self._execute("Cleanup_Older_Requests_Task", "cleanup older requests", CleanupOlderRequestsTask)
