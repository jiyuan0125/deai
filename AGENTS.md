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

**`SKILL.md` is the authoritative entry point. `check.py` mirrors the rules as code.** Keep `EMPTY_WORDS`, `AI_WORDS`, `PRONOUNS`, `GENERIC_CONCLUSIONS`, and `FORBIDDEN_PUNCT` in sync with `SKILL.md`. The linked `references/technical-writing.md` owns the guidance for `CODE_ID_PATTERNS` and `PROCESS_PATTERNS`; `references/task-construction.md` owns the Chinese year-code rule. Update the relevant guide and scanner together when a rule changes. The scanner is stdlib-only and does not load or route reference files.

## Publishing

No build. The skill is installed by linking the directory into the global skills path:

```bash
ln -s "$PWD" ~/.config/opencode/skills/deai
```

Use a symlink, not `cp -r` — repo edits take effect immediately with no re-copy step.

## Verifying changes

Run `check.py` against `examples/before-after.md` after any change to word lists or patterns. The "改后" (✅) passages in that file should produce zero hits — they are the canonical clean examples.

## 闸验收口径（改写交办用）

派改写或幂等检查任务时，闸要求二选一明示，不写含混的「闸红清零」：

- **原始零命中**：以 `check.py` 原始输出为准，不启用语域排版让位项。
- **非豁免零命中**：逐项登记让位项、原样引文、代码与确认的误报，复核后再验收。

要求原始零后不得拿让位项抵消。与平台硬格式或不可改引文冲突时，报冲突，不擅改。账单分列原始命中与复核后未豁免命中，不把两种结果都写成「闸零」。

## Content language

All content is Chinese. The de-AI rules in `SKILL.md` (comma/period only, no code identifiers, no AI buzzwords, etc.) apply to any Chinese text written in this repo, including commit messages and PR descriptions.
