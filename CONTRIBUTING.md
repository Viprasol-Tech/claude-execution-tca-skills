# Contributing

Thanks for helping traders measure and cut their execution costs. Fixes, new skills, better checklists and
corrections are all welcome.

## Ways to help

- **Fix a fact.** Link the paper, regulator rule text or exchange documentation for every fact. If a rule,
  cut-off time or fee is out of date, open a PR with the official source.
- **Improve a skill.** Each skill is a folder in `plugins/execution-desk/skills/`
  with a `SKILL.md` (YAML frontmatter `name` + `description`, then instructions).
- **Add a skill.** Same layout. Keep `SKILL.md` under 500 lines; put long
  reference material in a separate file linked from it.
- **Improve the scripts** in `execution-algos/scripts` and `tca-slippage/scripts`.
  They must stay standard-library only, make no network calls, and keep `--self-test` passing.

## Before you open a PR

```bash
python tests/validate_repo.py
python plugins/execution-desk/skills/execution-algos/scripts/exec_schedule.py --self-test
python plugins/execution-desk/skills/tca-slippage/scripts/tca.py --self-test
```

Never include API keys, account numbers or real client order data.

## Ground rules

- Accuracy over volume: cite primary sources (papers, rule text, exchange docs).
- Models are planning aids, not predictions; nothing here is financial or legal advice.
