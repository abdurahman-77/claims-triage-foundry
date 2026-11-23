"""Command line entry point: ``claims-triage run <claim.json>`` or ``claims-triage serve``."""

import argparse
import asyncio
import json
from pathlib import Path

from claims_triage.config import get_settings
from claims_triage.models import Claim
from claims_triage.telemetry import configure_telemetry
from claims_triage.workflow import triage_claim


def main() -> None:
    parser = argparse.ArgumentParser(prog="claims-triage")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Triage a single claim JSON file")
    run.add_argument("claim_file", type=Path)
    serve = sub.add_parser("serve", help="Start the HTTP API")
    serve.add_argument("--host", default="0.0.0.0")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.command == "serve":
        import uvicorn

        uvicorn.run("claims_triage.api:app", host=args.host, port=args.port)
        return

    settings = get_settings()
    configure_telemetry(settings)
    claim = Claim.model_validate(json.loads(args.claim_file.read_text()))
    result = asyncio.run(triage_claim(claim, settings))
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
