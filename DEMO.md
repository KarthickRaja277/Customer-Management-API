# Pull request and demo

## PR description
**Title:** Add HMAC webhook, integration tests and CI

- POST /webhooks/customer-events verifies HMAC-SHA256 and saves events in the background
- Migration 0002 adds the webhook_events table
- Integration tests for every endpoint against a separate PostgreSQL database
- GitHub Actions workflow with a PostgreSQL service container

## 5-minute demo
1. (0:00) Goal, stack and folder structure.
2. (0:45) /docs: create, list with pagination, search, update, delete.
3. (2:00) Errors: no API key (401), unknown id (404), duplicate email (409), bad email (422).
4. (2:45) Run `python scripts/send_webhook.py`; show the webhook_events table.
5. (3:45) Run the tests with coverage.
6. (4:30) Show the green GitHub Actions run and the merged PR.

## Likely questions
- **Why the raw body?** Re-serialised JSON can differ byte for byte, so the signature would not match.
- **Why compare_digest?** Its timing does not reveal how much of the signature was correct.
- **Why return 200 before processing?** Senders time out and retry if the reply is slow.
