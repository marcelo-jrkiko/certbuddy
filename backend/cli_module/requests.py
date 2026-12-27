"""Certificate request commands."""
import json
import os

from .base import CommandCategory, EXIT_OK


class RequestCommands(CommandCategory):
    name = "requests"
    help = "certificate requests"

    def add_commands(self, subparsers):
        processing = subparsers.add_parser("processing", help="list the requests being processed")
        processing.add_argument("--json", action="store_true", help="output JSON")
        processing.set_defaults(func=self.processing)

    def processing(self, args, config):
        from helpers.DataBackend import getMasterBackendClient

        backend = getMasterBackendClient()
        requests = backend.search("certificate_request", {"status": "processing"})
        requests = sorted(requests, key=lambda r: r.get("date_created") or "")

        if args.json:
            print(json.dumps(requests, indent=2, default=str))
            return EXIT_OK

        if not requests:
            print("No requests are being processed")
            return EXIT_OK

        print(f"{'ID':<38}{'DOMAIN':<36}{'CA':<24}{'CHALLENGE':<18}{'CREATED':<28}LOG")
        for r in requests:
            log_path = os.path.join(config.LOGS_DIR, f"request_{r.get('id')}.log")
            print(
                f"{str(r.get('id')):<38}{str(r.get('domain')):<36}{str(r.get('certificate_authority')):<24}"
                f"{str(r.get('challenge_type')):<18}{str(r.get('date_created')):<28}{log_path}"
            )
        return EXIT_OK
