"""Evaluate explicit labels independently of model output."""

from dataclasses import asdict, dataclass, field
from importlib.resources import files

from pydantic import BaseModel, ConfigDict, TypeAdapter

from .models import Category, Priority, Queue, Routed, Ticket
from .service import Triage


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    ticket: Ticket
    expected_category: Category
    expected_priority: Priority | None
    expected_queue: Queue


@dataclass
class Count:
    correct: int = 0
    total: int = 0

    def add(self, correct: bool) -> None:
        self.correct += int(correct)
        self.total += 1

    def to_dict(self) -> dict[str, int | float | None]:
        return {
            **asdict(self),
            "rate": round(self.correct / self.total, 4) if self.total else None,
        }


@dataclass
class Evaluation:
    category_accuracy: Count = field(default_factory=Count)
    priority_accuracy: Count = field(default_factory=Count)
    queue_accuracy: Count = field(default_factory=Count)
    auto_route_coverage: Count = field(default_factory=Count)
    auto_route_precision: Count = field(default_factory=Count)
    expected_review_recall: Count = field(default_factory=Count)
    queue_mismatch_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "cases": self.queue_accuracy.total,
            "category_accuracy": self.category_accuracy.to_dict(),
            "priority_accuracy": self.priority_accuracy.to_dict(),
            "queue_accuracy": self.queue_accuracy.to_dict(),
            "auto_route_coverage": self.auto_route_coverage.to_dict(),
            "auto_route_precision": self.auto_route_precision.to_dict(),
            "expected_review_recall": self.expected_review_recall.to_dict(),
            "queue_mismatch_ids": self.queue_mismatch_ids,
        }


def load_cases() -> list[Case]:
    fixture = files("ticket_triage").joinpath("data/evaluation.json").read_bytes()
    cases = TypeAdapter(list[Case]).validate_json(fixture)
    if not cases or len({case.id for case in cases}) != len(cases):
        raise ValueError("evaluation IDs must be unique and the fixture cannot be empty")
    return cases


def evaluate(svc: Triage, cases: list[Case]) -> Evaluation:
    report = Evaluation()
    for case in cases:
        decision = svc.assess(case.ticket)
        predicted = decision.assessment
        report.category_accuracy.add(
            predicted is not None and predicted.category == case.expected_category
        )
        if case.expected_priority is not None:
            report.priority_accuracy.add(
                predicted is not None and predicted.priority == case.expected_priority
            )
        queue_correct = decision.queue == case.expected_queue
        report.queue_accuracy.add(queue_correct)
        auto_routed = isinstance(decision, Routed)
        report.auto_route_coverage.add(auto_routed)
        if auto_routed:
            report.auto_route_precision.add(queue_correct)
        if case.expected_queue == Queue.REVIEW:
            report.expected_review_recall.add(not auto_routed)
        if not queue_correct:
            report.queue_mismatch_ids.append(case.id)
    return report
