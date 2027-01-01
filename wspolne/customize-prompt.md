# Fit konzoleto to me

konzoleto is a gamepad console for AI agents: Konsole on a Steam Deck, with herdr (a terminal window manager) running the
agents. Its menu (hold B) and stick wheels type prompts and commands into the agent's pane. The defaults assume Claude Code
and English or Polish. Look at my setup and fit them to me. Talk to me in my language.

## 1. Look, change nothing

- Is this the right machine? The menu lives where herdr runs. If `~/.config/konzoleto/tryb` says `ssh`, or
  `~/.local/bin/herdr-menu` is missing, stop and tell me to paste this prompt on the machine that runs herdr.
- The clone: `readlink -f ~/.local/bin/herdr-menu` points into it (usually `~/src/konzoleto`). Never edit anything in the
  clone. Read there: the section "Your own changes and updates" of `README.en.md`, the header of `herdr/menu.en.tsv` (the
  format) and `herdr/skills-menu.tsv` if it exists.
- What is already in `~/.config/konzoleto/`.
- Which agents are installed (claude, codex, agy, gemini, opencode, kimi, others), the system language, and the names and
  descriptions of my skills and custom commands.
- Do not open passwords, tokens, `.env` files, agents' login or settings files, or conversation history. Send none of my data
  anywhere; reading public documentation is fine.

## 2. Ask me, one short question at a time

1. Which of these agents do I really use, and which one most? (Skip it if there is only one.)
2. Should the menu labels and prompts be in my language? And the konzoleto skills, if they are installed?
3. Which prompts, commands or skills of mine do I use often enough to want them on a button?

## 3. Show a short plan and wait for my yes

List every file you will create or change. Know these limits and do not promise more:

- There is one menu for all agents. Commands starting with `/` go to whichever agent is in the pane, unchanged (only Kimi
  Code has a translation table, `kimi-mapa.tsv`). Keep the ones the agent I use most has, replace those it calls something
  else, and tell me which ones my other agents lack. Check the help or the official documentation, do not guess; what you
  cannot check, ask me about instead of removing it. Ordinary prompts work with every agent.
- Only with Claude Code: the jump to the start of the last answer (hold R3) and the konzoleto skills (`delegate`, `decide`,
  `orchestrate`, `queue`). Lists of links and commands from the conversation work with other agents too, but read them from the
  screen.
- konzoleto's own windows exist only in English and Polish (`~/.config/konzoleto/lang`: `en` or `pl`).

## 4. Make the changes

- Write only in `~/.config/konzoleto/` and, if I agreed, in the konzoleto skills. No sudo, nothing in Steam, the pad layout,
  the herdr config or the settings of my agents.
- First copy every file you will change to `~/.config/konzoleto/backup-<date>/`.
- `menu.tsv`: if I have none, start from a copy of `herdr/menu.en.tsv` (or `menu.tsv`, the Polish one). If I have one, change
  only what the plan names; rows I wrote myself stay word for word. Fields are separated by tabs.
- Do not rename the tabs and groups (`menu`, `koło`, `prompty`, `komendy`, `praca`, `sesja`…): they are keys, and the wheel
  sets must all stay. A wheel set has at most 8 rows and their order is the direction: put `-` where you take something out,
  and put a new item in place of a `-`, never at the end of a full set. In `praca` and `sesja` the diagonals need the D-pad:
  tell me if you use them.
- My own list no longer gets the rows of the konzoleto skills by itself: add them from `herdr/skills-menu.tsv` for the skills
  that are installed, without the first column (the skill's name). A skill installed as `konzoleto-decide` is started with
  `/konzoleto-decide`.
- Icons are matched by the exact text of the action. If you change prompts, copy `herdr/menu-ikony.tsv` next to my menu and
  add rows for the new texts (one emoji each).
- `agents.tsv`: the agents offered by "Start an agent" (menu item `herdr:start_agent`). To change the list, copy
  `herdr/agents.tsv` to `~/.config/konzoleto/`; that copy is used as a whole.
- Skills to translate: only `delegate`, `decide`, `orchestrate`, `queue` (or `konzoleto-…`) that konzoleto installed, listed in
  `~/.local/state/steamdeck/skills/installed.sha256`. Translate `SKILL.md` in place; keep `name`, commands, options, paths
  and status words, and keep the English trigger phrases next to the translated ones. Tell me first: a changed skill counts
  as mine, so konzoleto no longer updates or removes it.

## 5. Check and report

Run `HERDR_MENU_UKLAD=szeroki ~/.local/bin/herdr-menu-siatka ~/.config/konzoleto/menu.tsv --tsv`: every item of the menu has
to be there, with its icon. The wheels are not in that output, so check in the file that every set is there and has at most 8
rows. Then tell me briefly what you changed, what to press to see it (it works at once, no restart), and how to undo it:
which files to delete (without `menu.tsv` the default menu comes back) and which to restore from the backup.
