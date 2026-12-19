# Support Ticket Triage

Classify, prioritize, summarize, and route SaaS support tickets. A typed assessment crosses a separate routing policy. The service recommends a queue when the assessment passes policy and returns a reason-coded human review decision when the ticket or provider result needs attention. The CLI emits JSON for another system or operator to consume.

## Quick start

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/). These commands use synthetic fixtures and run without model credentials or outbound model calls.

```sh
uv sync --locked
uv run --locked ticket-triage demo
uv run --locked ticket-triage evaluate
printf '%s\n' '{"title":"Password reset","body":"I did not receive a verification code."}' |
  uv run --locked ticket-triage classify -
```

`classify` accepts standard input or a path to a UTF-8 JSON object with `title` and `body`. It returns either a recommended `queue` and validated `assessment`, or the `human-review` queue and a reason. `--threshold` changes the default routing threshold of 0.75.

| Category | Routed queue |
| --- | --- |
| Billing | `billing-operations` |
| Access | `account-support` |
| Technical | `technical-support` |
| Security | `security-response` |
| General | `customer-support` |
| Unknown | `human-review` |

Security assessments receive urgent priority. The backend cannot nominate a queue. Provider failure, invalid output, unknown intent, and scores below threshold all select human review. Actual ticket changes, paging, and message delivery are outside the CLI.

## Model adapter

The default keyword-based fake is deterministic and supports local development. The optional OpenAI Responses adapter sends ticket text to a fixed endpoint with `store: false`, a strict output schema, and no external tools. With `OPENAI_API_KEY` and `OPENAI_MODEL` configured in the environment, run:

```sh
uv run --locked ticket-triage classify --backend openai ticket.json
```

The API call transmits raw title and body to the model provider. Use approved synthetic or pre-redacted input. Treat summaries as untrusted text, keep secrets out of model input, and redact logs at the integration boundary. Vendor data handling depends on the account and platform configuration. The live adapter is tested through a mocked HTTP transport.

## Evaluation

The packaged fixture has 14 hand-labeled synthetic cases with a single expected queue per ticket. It includes paraphrases, ambiguity, negation, and a minority security class. Run `ticket-triage evaluate` to see actual counts and mismatch IDs:

| Metric | Denominator |
| --- | --- |
| Category accuracy | All labeled tickets, counting missing predictions as incorrect |
| Priority accuracy | Tickets with a labeled priority |
| Queue accuracy | All tickets, including those expected to go to review |
| Auto-route coverage | All tickets |
| Auto-route precision | Tickets the policy recommends routing |
| Expected review recall | Tickets labeled for human review |

The fixture tests behavior and illustrates failure modes. Production estimates require representative held-out tickets, class-specific risk thresholds, and monitoring of reviewer overrides. Neither the fake scores nor a model's self-reported confidence are calibrated probabilities.

## Checks

```sh
uv run --locked pytest -q
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked bandit -r src -q
```

See [interview notes](docs/interview-notes.md) for design choices and trade-offs.

See the [local verification report](docs/verification.md) for the recorded checks.
