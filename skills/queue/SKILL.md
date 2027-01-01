---
name: queue
description: Leaves a terminal command in the konzoleto queue, so that the user reads it and starts it with one button instead of copying and pasting (handy on a Steam Deck without a keyboard). Use when a command needs the user in person - sudo or another password, an interactive login, a hardware key, something they should watch - or when they say "queue", "/queue", "put it in the queue", "let me run it myself", "I don't want to paste this". Only on the machine where herdr runs. Not for commands you may run yourself, and not a way around a refused permission.
---

# queue: leave a command for the user to run

You add a command with a description. The user opens the queue (R1 + L3 on the pad, or "Commands to run" in the menu), reads the
whole text and approves it; only then does it run, in a new window with a real terminal, so `sudo` can ask for the password.

## How

```bash
~/.local/bin/herdr-queue add "Install ripgrep with pacman; asks for your password" - <<'EOF'
sudo pacman -S --needed ripgrep
EOF
```

It runs with bash in the directory from which you called `add`. A script file works too: `herdr-queue add "title" path/to/script.sh`
(the text is copied, later changes of the file do not count). `herdr-queue list`, `show ID` and `rm ID` manage what is waiting.
If the program is missing, give the command in your answer instead.

## Rules

1. **The title is honest and complete.** One sentence in the user's language: what it does and what it costs them (a restart, closed
   programs, deleted files, a password prompt). They decide by it.
2. **No secrets.** The text is stored in a file, shown on the screen and visible in the process list. Let the program ask.
3. **One matter per entry, short and readable.** Commands that depend on each other go into one entry with `set -e` as its first line.
   Otherwise add them in the order in which they should run.
4. **Never queue what the user has refused** or what a permission rule blocks you from doing; explain and ask instead.
   Queue something irreversible only when they asked for exactly that.
5. **Adding is not running.** Do not say it is done. Say in one line what is waiting and how to open the queue, and go on with work
   that does not depend on it. Check the result yourself (a version, a file, a service state) once the user says they ran it.
6. Invisible characters and characters that change the direction of text are refused. In a script write them as escapes (`\033`).

Called as "/queue" without details: take the command you have just proposed to the user; if there is none, ask which one.
