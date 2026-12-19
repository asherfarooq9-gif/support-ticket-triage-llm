import json
import sys

import pytest

from ticket_triage.backends import OfflineBackend
from ticket_triage.cli import main
from ticket_triage.evaluation import Count, evaluate, load_cases
from ticket_triage.service import Triage


def test_report_tracks_denominators_and_real_mismatches() -> None:
    cases = load_cases()
    report = evaluate(Triage(OfflineBackend()), cases)
    assert report.queue_accuracy.total == len(cases)
    assert report.priority_accuracy.total == sum(
        case.expected_priority is not None for case in cases
    )
    assert report.expected_review_recall.to_dict() == {"correct": 2, "total": 2, "rate": 1.0}
    assert report.auto_route_precision.total == report.auto_route_coverage.correct
    assert report.queue_accuracy.total - report.queue_accuracy.correct == len(
        report.queue_mismatch_ids
    )
    assert "billing-paraphrase" in report.queue_mismatch_ids


def test_zero_denominator_is_explicit() -> None:
    assert Count().to_dict() == {"correct": 0, "total": 0, "rate": None}


def test_cli_emits_json_for_demo_and_evaluation(monkeypatch, capsys) -> None:
    monkeypatch.setattr(sys, "argv", ["ticket-triage", "demo"])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["queue"] == "billing-operations"
    monkeypatch.setattr(sys, "argv", ["ticket-triage", "evaluate"])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["cases"] == len(load_cases())


def test_cli_does_not_echo_invalid_tickets(monkeypatch, capsys, tmp_path) -> None:
    ticket = tmp_path / "invalid.json"
    ticket.write_text('{"body": "confidential fixture value"}', encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["ticket-triage", "classify", str(ticket)])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert "confidential fixture value" not in capsys.readouterr().err
