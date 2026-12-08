# Security policy

## Reporting a vulnerability

Please report security problems privately through
[GitHub security advisories](https://github.com/Viprasol-Tech/claude-execution-tca-skills/security/advisories/new)
or by email to [support@viprasol.com](mailto:support@viprasol.com). Do not open a public issue.
We aim to reply within 3 working days.

## Scope

- The bundled scripts (`exec_schedule.py`, `tca.py`) read files you pass in, make no
  network calls and never place orders.
- Skill instructions that could lead an assistant to send live orders without the
  user's explicit say-so, leak API keys, or present a model estimate as a guarantee.

## Keep secrets out of chats

These skills never need exchange or broker credentials. Never paste API keys, account
numbers or client order data into an issue, pull request or chat; rotate any key that
was exposed.
