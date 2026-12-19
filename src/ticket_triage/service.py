"""Apply an explicit routing and abstention policy to backend predictions."""

from collections.abc import Mapping

from pydantic import ValidationError

from .backends import Backend, BackendUnavailable
from .models import Assessment, Category, Decision, Priority, Queue, Review, Routed, Ticket

_QUEUES = {
    Category.BILLING: Queue.BILLING,
    Category.ACCESS: Queue.ACCESS,
    Category.TECHNICAL: Queue.TECHNICAL,
    Category.SECURITY: Queue.SECURITY,
    Category.GENERAL: Queue.GENERAL,
}


class Triage:
    def __init__(self, backend: Backend, *, confidence_threshold: float = 0.75) -> None:
        if not 0 <= confidence_threshold <= 1:
            raise ValueError("confidence threshold must be between zero and one")
        self._backend = backend
        self._threshold = confidence_threshold

    def assess(self, ticket: Ticket) -> Decision:
        try:
            response = self._backend.assess(ticket)
        except BackendUnavailable:
            return Review(reason="provider_failure")

        try:
            # Revalidate even typed provider results at the routing boundary.
            if not isinstance(response, (Assessment, Mapping)):
                return Review(reason="invalid_assessment")
            assessment = Assessment.model_validate(response)
        except ValidationError:
            return Review(reason="invalid_assessment")

        if assessment.category == Category.SECURITY:
            assessment = assessment.model_copy(update={"priority": Priority.URGENT})
        if assessment.category == Category.UNKNOWN:
            return Review(reason="unknown_intent", assessment=assessment)
        if assessment.confidence < self._threshold:
            return Review(reason="low_confidence", assessment=assessment)
        return Routed(queue=_QUEUES[assessment.category], assessment=assessment)
