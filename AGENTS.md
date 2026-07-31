# AGENTS.md

## What this repo is

`deai` is an opencode skill that removes AI writing traces from Chinese text. It ships two deliverables: `SKILL.md` (the writing guide, used as an LLM system prompt) and `check.py` (a heuristic scanner for AI patterns). No build step, no dependencies, no test suite.

## Running check.py

`check.py` is **stdlib-only** — no venv, no `pip install`:

```bash
python3 check.py examples/before-after.md          # text report
python3 check.py examples/before-after.md --format json
cat some_text.md | python3 check.py -               # stdin
```

## The one thing to get right

**`SKILL.md` is the authoritative rules source. `check.py` mirrors those rules as code.** The word lists in `check.py` (`EMPTY_WORDS`, `AI_WORDS`, `PRONOUNS`, `GENERIC_CONCLUSIONS`, `FORBIDDEN_PUNCT`, `CODE_ID_PATTERNS`, `PROCESS_PATTERNS`) must stay in sync with the corresponding sections in `SKILL.md`. Editing one without the other creates a mismatch between what the guide teaches and what the scanner enforces.

## Publishing

No build. The skill is installed by linking the directory into the global skills path:

```bash
ln -s "$PWD" ~/.config/opencode/skills/deai
```

Use a symlink, not `cp -r` — repo edits take effect immediately with no re-copy step.

## Verifying changes

Run `check.py` against `examples/before-after.md` after any change to word lists or patterns. The "改后" (✅) passages in that file should produce zero hits — they are the canonical clean examples.

## Content language

All content is Chinese. The de-AI rules in `SKILL.md` (comma/period only, no code identifiers, no AI buzzwords, etc.) apply to any Chinese text written in this repo, including commit messages and PR descriptions.
