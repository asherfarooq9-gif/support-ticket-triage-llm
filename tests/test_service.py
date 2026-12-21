from collections.abc import Mapping
from dataclasses import dataclass

import pytest
from pydantic import ValidationError

from ticket_triage.backends import BackendUnavailable, OfflineBackend
from ticket_triage.models import Assessment, Category, Priority, Queue, Review, Routed, Ticket
from ticket_triage.service import Triage

ACCESS = Ticket(title="Account login", body="I could not receive my verification code.")
VALID = {
    "category": "access",
    "priority": "normal",
    "summary": "Customer needs help with account verification.",
    "confidence": 0.75,
}


@dataclass
class Stub:
    response: Assessment | Mapping[str, object]

    def assess(self, ticket: Ticket) -> Assessment | Mapping[str, object]:
        return self.response


def test_offline_routes_known_intent() -> None:
    result = Triage(OfflineBackend()).assess(ACCESS)
    assert isinstance(result, Routed)
    assert result.queue == Queue.ACCESS
    assert result.assessment.category == Category.ACCESS


def test_threshold_includes_exact_boundary() -> None:
    result = Triage(Stub(VALID), confidence_threshold=0.75).assess(ACCESS)
    assert isinstance(result, Routed)
    assert result.queue == Queue.ACCESS


def test_unknown_and_low_confidence_have_different_review_reasons() -> None:
    ambiguous = Ticket(title="Billing and login", body="I need help with both.")
    unknown = Triage(OfflineBackend()).assess(ambiguous)
    low = Triage(Stub({**VALID, "confidence": 0.74})).assess(ACCESS)
    assert isinstance(unknown, Review)
    assert unknown.reason == "unknown_intent"
    assert unknown.queue == Queue.REVIEW
    assert isinstance(low, Review)
    assert low.reason == "low_confidence"
    assert low.assessment is not None


def test_security_category_sets_urgent_priority_and_fixed_queue() -> None:
    result = Triage(Stub({**VALID, "category": "security", "priority": "low"})).assess(ACCESS)
    assert isinstance(result, Routed)
    assert result.queue == Queue.SECURITY
    assert result.assessment.priority == Priority.URGENT


@pytest.mark.parametrize(
    "overrides",
    [
        {"category": "staging"},
        {"summary": " "},
        {"summary": "Bad \ud800"},
        {"summary": "x" * 301},
        {"confidence": float("nan")},
        {"confidence": "0.99"},
        {"queue": "another-queue"},
    ],
)
def test_bad_assessments_are_quarantined(overrides: dict[str, object]) -> None:
    result = Triage(Stub(VALID | overrides)).assess(ACCESS)
    assert isinstance(result, Review)
    assert result.reason == "invalid_assessment"
    assert result.assessment is None


def test_typed_instances_are_revalidated() -> None:
    invalid = Assessment.model_construct(**{**VALID, "confidence": -1})
    result = Triage(Stub(invalid)).assess(ACCESS)
    assert isinstance(result, Review)
    assert result.reason == "invalid_assessment"


def test_provider_failure_has_stable_review_reason() -> None:
    class Unavailable:
        def assess(self, ticket: Ticket) -> Assessment:
            raise BackendUnavailable("provider diagnostic")

    result = Triage(Unavailable()).assess(ACCESS)
    assert result == Review(reason="provider_failure")
    assert "diagnostic" not in result.model_dump_json()


@pytest.mark.parametrize("value", [-0.1, float("nan"), 1.1])
def test_threshold_bounds(value: float) -> None:
    with pytest.raises(ValueError, match="threshold"):
        Triage(OfflineBackend(), confidence_threshold=value)


@pytest.mark.parametrize(
    "fields",
    [
        {"title": " ", "body": "Help"},
        {"title": "Help", "body": "x" * 5001},
        {"title": "Help", "body": "Please respond", "origin": "example"},
    ],
)
def test_ticket_validation(fields: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Ticket.model_validate(fields)


def test_invalid_unicode_ticket_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Ticket(title="Bad \ud800", body="Help")
