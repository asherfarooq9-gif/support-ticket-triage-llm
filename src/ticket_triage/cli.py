"""Run a reproducible demo, classify JSON input, or evaluate the offline baseline."""

import argparse
import json
import os
import sys
from pathlib import Path

import httpx
from pydantic import ValidationError

from .backends import OfflineBackend, OpenAIBackend
from .evaluation import evaluate, load_cases
from .models import Ticket
from .service import Triage

MAX_INPUT_BYTES = 64 * 1024


def _read_ticket(source: str) -> Ticket:
    if source == "-":
        data = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
    else:
        with Path(source).open("rb") as file:
            data = file.read(MAX_INPUT_BYTES + 1)
    if len(data) > MAX_INPUT_BYTES:
        raise ValueError("ticket JSON exceeds the input size limit")
    return Ticket.model_validate_json(data)


def main() -> int:
    parser = argparse.ArgumentParser(prog="ticket-triage", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="route the first synthetic ticket")
    sub.add_parser("evaluate", help="score the offline backend on the bundled labeled cases")
    classify = sub.add_parser("classify", help="read a ticket JSON file or standard input")
    classify.add_argument("input", help="file path, or - for standard input")
    classify.add_argument("--backend", choices=["offline", "openai"], default="offline")
    classify.add_argument("--threshold", type=float, default=0.75)
    args = parser.parse_args()

    if args.command == "demo":
        decision = Triage(OfflineBackend()).assess(load_cases()[0].ticket)
    elif args.command == "evaluate":
        report = evaluate(Triage(OfflineBackend()), load_cases())
        print(json.dumps(report.to_dict(), indent=2))
        return 0
    else:
        try:
            ticket = _read_ticket(args.input)
        except (OSError, ValidationError, ValueError):
            parser.error("expected a readable ticket JSON object with valid title and body")
        if not 0 <= args.threshold <= 1:
            parser.error("threshold must be between zero and one")
        if args.backend == "openai":
            api_key = os.getenv("OPENAI_API_KEY")
            model = os.getenv("OPENAI_MODEL")
            if not api_key or not model:
                parser.error("configure OPENAI_API_KEY and OPENAI_MODEL for the openai backend")
            with httpx.Client(timeout=12.0) as client:
                backend = OpenAIBackend(client, api_key=api_key, model=model)
                decision = Triage(backend, confidence_threshold=args.threshold).assess(ticket)
        else:
            decision = Triage(OfflineBackend(), confidence_threshold=args.threshold).assess(ticket)

    print(decision.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
