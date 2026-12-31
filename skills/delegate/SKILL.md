---
name: delegate
description: Hands a task over to a NEW agent session in a new herdr tab or pane, with the prompt already written, so the user types nothing there (handy on a Steam Deck). You write a self-contained task file, the script opens the tab, starts the agent and tells it to carry the file out; the current session stays. Use when the user says "delegate", "/delegate", "hand this over to a new session", "open a new session for this", "do this in a separate tab", "delegate this". Works only inside herdr (HERDR_ENV=1). Not for working through a whole list of backlog tasks (use orchestrate).
---

# delegate: hand a task over to a new session

Goal: move a task to a fresh session in one step. The user **types nothing** in the new session, and this one goes on.

## 1. Check that this is herdr

```bash
test "${HERDR_ENV:-}" = 1
```

Outside herdr say so in one sentence and offer to do the task here. Do not run the script.

## 2. Write the task file (the part that matters)

The new session **does not know this conversation**. The file has to be enough on its own. Write it to a temporary file; the
script keeps a copy in `~/.cache/delegate/`. Layout:

```markdown
# Task: <project>: <title>

You work in `<directory>`. The user does not want to type anything: work on your own to the end and ask only about
things that cannot be undone.

## Context
- files, notes and tickets to read first, given as PATHS
- what was agreed in the conversation and is written nowhere else (choices made, options turned down)

## What to do
- numbered requirements, formats, edge cases
- what must NOT be touched

## Rules
- how to run the tests and what has to pass; project rules that are easy to forget
- whether to commit, and whether pushing is allowed
- finish with a short summary in the user's language
```

Give exact paths instead of "this file", quote the user's decisions word for word, leave out secrets. The new session has no more
rights than this one: do not write that something was approved when the user did not approve it.

## 3. Run the script

`delegate.sh` lies next to this file:

```bash
bash ~/.claude/skills/delegate/delegate.sh --file <task file> --label "<short name>" --cwd <project directory>
```

- `--model NAME`: model for the new session (Claude Code: `haiku` for small things, `sonnet`, `opus` for hard work). Without it the
  agent uses its default.
- `--skill NAME`: the task is the work of a skill. The new session is then told to call that skill first; without this it often does
  the task its own way. In the file describe the scope as you would in the argument of the skill. Claude Code only.
- `--kind claude|codex`: which agent to start (default: `claude`). Codex does not read `CLAUDE.md`: put the rules it has to follow
  into the file.
- `--layout auto|tab|right|down`: `auto` opens a tab when the current pane is narrower than 160 columns (a Steam Deck), otherwise it
  splits to the right. A layout the user asked for always wins.
- `--about "SENTENCE"`: one sentence for the user about the task; it opens the first message of the new session.
- `--env KEY=VALUE`: a variable for the new pane. Needed when the user's shell starts a menu or another program of its own: the
  script then ends with `agent_pane_busy`, and a variable that turns that program off helps.
- `--focus`: switch to the new session (by default the view stays here).

The result is one line of JSON (`tab`, `pane`, `agent`, `file`, `layout`). Exit code 2: wrong arguments or not in herdr; 3: the
agent did not start.

## 4. Check and report

```bash
herdr pane read <pane> | tail -15
```

Tell the user in 2–3 sentences: the name of the tab, what the agent got, and that there is nothing to type. If the new session stops
at a question (for example whether to trust the directory), say so and do not answer it for the user. Do not wait for the result and
do not keep checking, unless the user asks (`herdr agent read <agent>`).
