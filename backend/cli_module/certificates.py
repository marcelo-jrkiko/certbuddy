"""Certificate commands."""
import datetime
import json
import sys

from .base import CommandCategory, EXIT_OK, EXIT_FAILED

# Certificates expiring within this many days are listed as "expired".
EXPIRY_WINDOW_DAYS = 7


class CertificateCommands(CommandCategory):
    name = "certificates"
    help = "certificates"

    def add_commands(self, subparsers):
        expired = subparsers.add_parser(
            "expired", help=f"list expired certificates and those expiring within {EXPIRY_WINDOW_DAYS} days"
        )
        expired.add_argument("--active-only", action="store_true", help="only certificates still marked active")
        expired.add_argument("--json", action="store_true", help="output JSON")
        expired.set_defaults(func=self.expired)

        renew = subparsers.add_parser("renew", help="renew an active certificate by ID")
        renew.add_argument("id", help="certificate ID")
        renew.set_defaults(func=self.renew)

    def expired(self, args, config):
        from helpers.DataBackend import getMasterBackendClient

        backend = getMasterBackendClient()
        limit = datetime.datetime.now() + datetime.timedelta(days=EXPIRY_WINDOW_DAYS)
        query = {"expires_at": {"_lte": limit.isoformat()}}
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
        print(f"{'ID':<38}{'COMMON NAME':<40}{'EXPIRES AT':<28}{'ACTIVE':<8}RENEWABLE")
        for c in certs:
            print(
                f"{str(c.get('id')):<38}{str(c.get('common_name')):<40}{str(c.get('expires_at')):<28}"
                f"{str(bool(c.get('is_active'))):<8}{bool(c.get('can_renew', True))}"
            )
        return EXIT_OK

    def renew(self, args, config):
        from engine.CertificateRequester import CertificateRequester
        from helpers.DataBackend import getMasterBackendClient
        from helpers.TaskLogging import get_task_logger

        backend = getMasterBackendClient()
        cert = backend.get_item("certificates", args.id)
        if not cert:
            print(f"Certificate {args.id} not found", file=sys.stderr)
            return EXIT_FAILED
        if not cert.get("is_active"):
            print(f"Certificate {args.id} is not active, only active certificates can be renewed", file=sys.stderr)
            return EXIT_FAILED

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
        request_id = requester.get_request_status(thread_id).get("request_id")
        request = backend.get_item("certificate_request", request_id) if request_id else {}
        status = request.get("status")
        if status == "issued":
            print(f"Certificate {args.id} renewed (new certificate: {request.get('certificate')})")
            return EXIT_OK
        error = (request.get("config") or {}).get("error")
        print(f"Renewal did not complete (status: {status}){': ' + error if error else ''}", file=sys.stderr)
        return EXIT_FAILED
