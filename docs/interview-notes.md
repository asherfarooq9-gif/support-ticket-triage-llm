# Interview notes

## Walkthrough

1. Run the demo to see a billing ticket classified, summarized, and assigned to a fixed queue.
2. Run the evaluator and inspect the mismatch IDs. Explain how coverage and precision change when the policy abstains.
3. Pipe an ambiguous ticket into `classify` and explain why the review queue is an explicit outcome.
4. Inspect the mocked HTTP test to see the schema and provider error behavior.

## Design decisions

- The backend proposes a category, priority, summary, and score. The routing policy controls the queue and enforces urgent priority for a security assessment. This gives queue changes an explicit code-review boundary.
- A fake gives repeatable unit tests and fast local runs. Its literal rules struggle with synonyms and negation. The production adapter uses the same validation path and a fixed endpoint, with no automatic actions.
- An abstention policy trades coverage for lower routing risk. Evaluate priority errors and override rates as well as aggregate accuracy. The threshold is a configuration choice pending calibration on representative data.
- Provider or output failures produce a reason-coded review outcome. Operators can act on it without parsing arbitrary model error text.
- Ticket inputs are character- and byte-bounded. The provider adapter caps response bytes and gives the model no tools. Treat summary content as untrusted and use access control, retention policies, and redaction if integrating real support data.

## Questions to expect

**How would you make this safe to operate at scale?** Put a durable queue in front of the classifier and key each attempt by ticket ID and taxonomy version. Record decisions with a revision trail. Route integrations should be idempotent. Keep human review visible and alert on growing backlog.

**How would you detect drift?** Audit a time-split, anonymized sample, stratified by product and category. Track per-queue precision and recall, coverage, human overrides, and urgent false negatives. Compare a new provider or threshold in shadow mode first.

**What is a claim you can make from this repository?** The offline evaluator reproduces fixture metrics and highlights which tickets were routed incorrectly. The fixture is synthetic and small. A production performance claim requires an independent labeled sample.
