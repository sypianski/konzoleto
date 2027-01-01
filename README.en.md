# konzoleto

English: this file. Polish: [README.md](README.md).

A gamepad-driven console for the Steam Deck: Konsole in full screen, Steam Input button layouts and all the context menus
(the menu under B, the wheels on the sticks, the "tools" list under L3, project and task pickers). Everything in one repo.


## How it works

```
 Steam Deck                                         machine running herdr (this Deck, your host or the author's VPS)
┌───────────────────────────────┐   ssh            ┌─────────────────────────────────────────┐
│ pad ─ Steam Input ─▶ key      │ ───────────────▶ │ herdr (config.toml binds the chords to  │
│      chords (ctrl+alt+…, F)   │                  │ popups) ─▶ herdr/bin/herdr-*            │
│ Konsole (full screen) + tmux  │ ◀── clipboard    │        item list: herdr/menu.tsv       │
└───────────────────────────────┘     (OSC 52)     └─────────────────────────────────────────┘
        konsole-deck/  menuo-deck/                              herdr/
```

The pad does not send commands, it sends **keys**. Steam Input turns buttons into key chords (for example, B held down →
`ctrl+alt+d`), herdr binds those chords to popups, and a popup is one of the `herdr-*` scripts. That is why everything works
over plain ssh — or without ssh, when herdr runs on the Deck itself (see below).

## First run: where the host comes from

Konsole and the pad layout need herdr: without it the pad chords have nothing to call. There are two ways; you pick one when
`install.sh deck` asks (Enter = herdr on this Deck, installed right away) or later with `bash install.sh tryb` (in the clone, on a Deck usually `~/src/konzoleto`), which shows the state and asks, and with an
argument (`lokalnie` = local, `ssh`, `brak` = none) does its job right away. The choice is kept in `~/.config/konzoleto/tryb`;
without that file Konsole behaves as before (tmux "lokalnie", you connect to the host yourself), and `install.sh deck` without a
terminal only suggests `install.sh tryb` (`KONZOLETO_HERDR=1` installs herdr without asking, `0` skips the step).
`install.sh deck --uninstall` also removes the herdr that konzoleto installed.

- **A. herdr on the Deck** — `bash install.sh tryb lokalnie` (or just `bash install.sh herdr-lokalnie`). **With your
  consent** (a y/N question or `KONZOLETO_HERDR=1`) the installer downloads from the official herdr release
  (`github.com/herdrdev/herdr`, Apache-2.0) the version pinned in `herdr/HERDR_PRZYPIETY`, **checks its SHA256 checksum before
  installing** (a wrong or missing checksum = refusal, nothing is installed), copies the file to `~/.local/bin/herdr` (the
  previous one to a backup), turns off the check for newer versions in the herdr config, runs `install.sh host` (the `herdr-*`
  scripts, the pad part of the config). The menu starts from the default list in the repo; your own goes to
  `~/.config/konzoleto/menu.tsv` (section "Your own changes and updates"). A new Konsole tab starts herdr. Undo: `bash install.sh herdr-lokalnie --uninstall`.
- **B. herdr on your own machine** — `bash install.sh tryb ssh` (or `bash install.sh polacz`, "connect"). The wizard asks for
  the host address and user, and every step shows what it will do first: it uses the key `~/.ssh/konzoleto_ed25519` or (with
  consent) the existing `~/.ssh/id_ed25519`, or creates a new dedicated key (existing keys are never overwritten; a passphrase
  is your choice), writes at the top of `~/.ssh/config` a `# >>> konzoleto` … `# <<< konzoleto` block with the alias
  `konzoleto-host` (`SetEnv LC_URZADZENIE=deck`, the rest of the file unchanged, backup `config.bak-konzoleto`), prints the
  public key and the `ssh-copy-id` command (it runs it only on your "y") and tests the connection (`BatchMode`, short timeout)
  and whether herdr is on the host. On a Tailscale network `HostName` can be a tailnet address (konzoleto installs nothing for
  it). A new Konsole tab runs `ssh -t konzoleto-host` and starts herdr on the host. The host needs herdr and the scripts: there,
  `bash install.sh herdr-lokalnie` (Linux x86_64) or your own herdr plus `bash install.sh host`. Removing the block:
  `bash install.sh polacz --usun`.
- `bash install.sh tryb brak` — no herdr: Konsole starts plain tmux and says in one sentence that pad chords do not work
  without herdr. `bash install.sh tryb --usun` goes back to the default behaviour.

**AI agent.** herdr starts an agent in its panes (e.g. Claude Code, the `claude` command, or another agent in PATH). konzoleto
neither installs it nor logs it in: do that yourself on the machine where herdr runs. `bash install.sh doctor` shows the mode,
whether the host is reachable (ssh mode), the local herdr version against the pinned one and whether `claude` is in PATH
(lokalnie mode).

An agent starts without a keyboard: **R1 + Y**, or "Start an agent" in the menu under B, shows the installed agents (Claude Code,
Codex, Antigravity, Gemini CLI, Kimi Code, OpenCode), each with a new conversation and, where the program can do it, continuing the
last one and choosing from a list. The agent starts in the current pane when an idle shell stands there, otherwise in a new window of
the project.

**Command queue.** A command that needs you (the `sudo` password, a login) is put aside by the agent with
`herdr-queue add "title" file.sh` (or `-` and the text on stdin). You open the queue with **R1 + L3**, or "Commands to run" in the menu under B,
read the whole text and approve it with A, which works only once you have reached the end. The command starts in a new window with a real terminal,
in the directory from which it was added; X removes it from the queue. Several marked ones run one after another and stop at the first error, and a
failed one stays in the queue. Exactly the approved text runs; a text with invisible characters, or ones that change the direction of writing, is
refused when it is added. The queue is not a sandbox: an approved command has your permissions, and an agent that you allow to run commands can do so
without the queue. Data: `~/.local/share/konzoleto/queue/`.

Claude Code knows the queue through the skill `queue` (see "Skills" below). For another agent put this into `AGENTS.md`:

```markdown
When a command needs me in person (sudo, a password, a login), do not ask me to paste it. Queue it:
`~/.local/bin/herdr-queue add "<what it does and what it costs, one sentence>" - <<'EOF'` … `EOF`.
It runs only after I approve it, so do not say it is done. No secrets in the text.
```

## Repo layout

| Directory | Where it runs | What it contains |
|---|---|---|
| `konsole-deck/` | Deck | Konsole profile, colour schemes, toolbars hidden through `kxmlgui`, a KWin rule, **Steam Input layouts** (`steam-input/`: the `gen*.py` generators, `apply_neptune.py`, ready-made `controller_*_konsole.vdf` files for the Deck, DualSense, Xbox, Switch Pro, 8BitDo). Description of the buttons: [`konsole-deck/README.md`](konsole-deck/README.md) (in Polish) |
| `menuo-deck/` | Deck | tmux with `set-clipboard on`, so a selection made in herdr lands in the Deck's clipboard; `start.sh` starts herdr locally or over ssh once a mode is chosen |
| `herdr/` | machine running herdr | the scripts in `herdr/bin/` (`herdr-*`: menus, wheels, pickers, the pad shortcut cheat sheet, sending links and files to the Deck), `config-pad.toml` (the pad chords for herdr) and the **default data**: `menu.tsv` + `menu.en.tsv` (menu items and wheel fields, in Polish and English), `menu-ikony.tsv`, `skroty.tsv` + `skroty.en.tsv` (prompts under chords), `kimi-mapa.tsv`, `agents.tsv` (the AI agents to start), `project-categories.tsv` (categories of the project wizard), `profile-urzadzen.tsv`, `urzadzenia.przyklad.tsv` (an example table of device addresses), `sciagawka.tsv` + `sciagawka.en.tsv` (the content of the cheat sheet shown while ≡ is held), `lib/` (path resolution, config merging) |
| `wspolne/` | Deck / host | `tryb.sh` (`install.sh tryb`, `herdr-lokalnie`, `polacz`: where herdr comes from; `blok_ssh.py` = the block in `~/.ssh/config`), `kopia.sh` (installation with backup, and uninstallation), `zaleznosci.sh` (dependency check), `doctor.sh` (`install.sh doctor`: diagnostics and a report for issues), `vdf.py` and `steaminput.py` (building blocks of the Steam Input layouts) |
| `daemons/` | Deck | the pad daemons that read the controller from hidraw: `salto` (L4/R4 = switching apps) and `rado` (R2 + left stick = mouse wheel, a tap of R2 = jump to the agent); the program, user service, installer and tests of each. Description and settings: [`daemons/README.en.md`](daemons/README.en.md) |
| `butiko/` | Deck | `apps.d/` entries (konzoleto, Menuo, Salto, Rado) and the recipe for the Butiko store (`nakladka.sh`, `wpisy.sh`) |
| `skills/` | machine running the agents | optional skills for Claude Code: `delegate`, `decide`, `orchestrate`, `queue` (see "Skills" below) |
| `art/` | — | konzoleto covers and icon: the "konzoleto" entry in Butiko and the artwork of the "konzoleto" shortcut in the Steam library |
| `.github/ISSUE_TEMPLATE/` | GitHub | bilingual issue forms (a bug with a `doctor` report, a suggestion) |
| `tests/` | — | regression tests (see below) |

Your own things do not go into these directories but into the overlay `~/.config/konzoleto/` (section "Your own changes
and updates").


## Components and dependencies

What each part does, where it comes from, and what stops working without it. `bash install.sh doctor` checks these components
(the daemon services with a one-sentence "what stops working without it", herdr, the font, the dependencies), and `status`
shows the state in short. The pad layout assumes the daemons are running: without one of them the matching button is simply
dead (the rest of the layout works), but the layout does not hide it yet (see "What the repo deliberately does not contain").

| Component | What it is for | Where it comes from | What stops working without it |
|---|---|---|---|
| **Konsole + pad layout** (`konsole-deck/`) | fullscreen Konsole (profile, colours, font, KWin rule) and the Steam Input layout that turns the Deck into a remote for herdr | this repo; Butiko: the "konzoleto" entry, or `install.sh deck` | the pad has no layout (buttons do what the default Steam layout does) and Konsole is the plain one |
| **Menuo** (`menuo-deck/`) | Konsole starts in tmux with the OSC 52 clipboard | this repo; Butiko: the "Menuo" entry | a selection made in herdr does not reach the Deck clipboard (Paste from the on-screen keyboard has nothing to paste) |
| **herdr** | a terminal window and pane manager (AI agents in panes); the menus, wheels and pad shortcuts open inside it | another project (Apache-2.0): a pinned version downloaded with consent (`install.sh herdr-lokalnie`) or herdr on your own machine over ssh (`install.sh polacz`); the `herdr/bin/*` scripts come from this repo (`install.sh host`) | the pad chords do nothing; only plain Konsole in tmux remains |
| **frapo** (`konsole-deck/frapo/`) | a tap of ≡ opens the Steam on-screen keyboard (it does not when ≡ is pressed together with View) | this repo, `install.sh deck`; the service and Steam remote debugging (CEF) only with the "debug" consent | a tap of ≡ does not open the on-screen keyboard (holding ≡ = cheat sheet and the rest of the layout work) |
| **salto** (`daemons/salto/`) | app switcher on the paddles: L4 previous, R4 next (apps are closed from the Steam menu) | this repo: `install.sh salto` (`install.sh deck` does it too) or Butiko: the "Salto" entry. No sudo; talking to the Steam interface (CEF) only with the "debug" consent | L4/R4 do not switch apps |
| **rado** (`daemons/rado/`) | R2 + left stick ↑/↓ = mouse wheel (scrolling); a tap of R2 = jump to the agent that is waiting | this repo: `install.sh rado` (`install.sh deck` does it too) or Butiko: the "Rado" entry. No sudo, Steam is not touched | that scrolling and that jump do not work (on the built-in Deck the layout has no wheel in Steam Input then) |
| **klavaro** | outside this repo, its behaviour is not described here | outside this repo (Butiko: "Klavaro") | nothing in this repo's layout or scripts requires it |
| **yuntilo** | outside this repo, its behaviour is not described here | outside this repo | nothing in this repo's layout or scripts requires it |
| **Diktilo** (`diktilo-deck`) | dictation: a tap of View (the first starts, the second ends and types the text; on external pads a tap of Select) and voice feedback: L4 + R4 held together | part of the vaporilo family, but a separate program (GPL-3.0) outside this repo; `install.sh deck` first asks in a terminal whether to install it, on its own: `install.sh diktilo` | dictation and voice feedback do not work (a tap of View then does nothing; the rest of the layout works) |
| **Butiko** | the Deck app store: installs and updates "konzoleto", "Menuo", "Salto" and "Rado" from this repo (the "Update" button) | outside this repo: a [public package](https://github.com/sypianski/butiko-versioni), free for non-commercial use; `install.sh deck` installs it with the rest (`--no-butiko` skips it), on its own: `install.sh butiko` | you update by running the install command again, with no "Update" button |

The font "FantasqueSansM Nerd Font Mono" is a component of its own, described in "Installation and updates" (it is downloaded with consent; the repo does not contain it).

## Installation and updates

Two sides: on the **Deck** one command (below), on a **machine running herdr** `install.sh host`. The command also
installs Butiko, the app store that then updates konzoleto with a button; you can also update by running the same command again.

Installer messages are available in Polish and English (language follows `$LANG`, override with `KONZOLETO_LANG=pl|en`).

### Steam Deck — Butiko

Butiko is the app store on the Deck. It has four entries: **konzoleto** (Konsole settings + the pad layout; the entry was called "Konsole" until 0.3.3), **Menuo**
(tmux with the clipboard), and **Salto** and **Rado** (the pad daemons from `daemons/`, each on its own). "Install" clones the repo to `~/src/konzoleto` and runs the recipe `butiko/nakladka.sh`; when
there is a new version, Butiko shows "Update" and does the rest by itself. You copy nothing by hand and run nothing from
another machine.

Butiko has no terminal, so after the first installation the questions (pad layout, Steam shortcut, font, herdr, dictation) open in a Konsole
window (`wspolne/first_run.sh`): in Desktop Mode by themselves, once, right after installing, and otherwise when you press "Open" at
konzoleto, until you have answered them. "n" at the start means "not now and do not ask again"; the consents to changes in Steam default to "no".

- **How Butiko learns about the entries.** The Butiko manifest (`apps.toml` in the `butiko` repository, from the release after 0.7.0) points
  at konzoleto. Older releases point at the `steamdeck` repo, where `konsole-deck/install.sh` and `menuo-deck/install.sh`
  are redirects: they clone konzoleto and run its recipe. On every update the recipe installs the `butiko/apps.d/*.toml`
  entries into `~/.config/butiko/apps.d/` (they win over the manifest and survive Butiko's self-update), so you change the
  description, `paths` or the recipe in this repo, without a new Butiko release. In the redirect case the recipe also moves
  Butiko's markers (`~/.local/state/butiko/<id>.commit`) over to konzoleto commits, so both entries are "up to date" right
  away. The Salto and Rado entries are not written on a Deck where that daemon is managed from another source (see
  [`daemons/README.en.md`](daemons/README.en.md), "A daemon installed from another source").
- **When "Update" appears.** That depends on the channel of the Butiko entry (`butiko/apps.d/*.toml`, field `channel`).
  In the public release the entries have `channel = "tags"`: Butiko follows **releases**, that is the tags `vX.Y.Z` of
  the public repo, not the tip of a branch. "Update" appears when there is a release newer than the installed one; the
  update switches the clone in `~/src/konzoleto` to that tag and runs the recipe. Code outside a release is never
  installed, and Butiko can go back to the previous release. The number Butiko displays is `VERSION` of the tag.
- **The pad layout (Steam Input).** Step 3 of the Konsole recipe compares a hash of the layout files
  (`controller_*_konsole.vdf` without `proba/`, `apply_neptune.py`, `apply-on-deck.sh`, `skrot_herdr.py`,
  `wspolne/vdf.py`) with the last one applied. If nothing changed, nothing happens. After a change the files go to
  `~/.config/konsole-deck/steam-input/`, and applying them requires restarting Steam, which in Game Mode closes the running
  apps, so it **does not happen during the update**: the user service `konzoleto-uklad` waits until nothing is open in Game
  Mode (neither Butiko nor Konsole) for two readings in a row, and only then restarts Steam (about half a minute) — **only
  with the "restart" consent** (section "Changes to the Steam client"); without it the layout waits until you apply it
  yourself (`uklad.sh teraz`). In
  Desktop Mode it keeps waiting; the waiting survives a reboot of the Deck. Details and state:
  `konsole-deck/steam-input/uklad.sh` (`stan`, `teraz`), the log `journalctl --user -u konzoleto-uklad` and
  `/tmp/konsole-apply.log`.
  - Right away, without waiting (for example from Konsole in Desktop Mode): `bash ~/.config/konsole-deck/steam-input/uklad.sh teraz`.
  - Without the automatic restart: `touch ~/.config/konzoleto/uklad-recznie` (then only `uklad.sh teraz` applies it).
  - **A Steam client update** reverts the `apply_neptune.py` patches in Steam's files (the "Paste" key, ≡ hiding the
    keyboard). The layout files' hash does not change then, but `apply_neptune.py stan` detects the revert (shown by
    `status` and `doctor`), and with the "latki" consent an update and the `konzoleto-uklad` service reapply the patches
    (section "Changes to the Steam client").
- **Dependencies and the "konzoleto" shortcut.** Before changing anything, the installer (Butiko, `install.sh deck`,
  `install.sh host`) checks for programs (`wspolne/zaleznosci.sh`): missing required ones (Deck: tmux, xprop, xdotool,
  kwriteconfig6, kreadconfig6, python3; host: jq, tmux, python3) abort the installation with a list of the form "missing: X —
  needed for: Y — how to install: Z" (a hint only; the installer installs nothing); recommended ones (bash or fish as the login
  shell — with another one tmux from menuo-deck, and herdr in it, does not start by itself; the microphone; on the host: herdr, backlog, claude, gh) only produce a warning. `install.sh status` shows the gaps briefly;
  `KONZOLETO_BEZ_ZALEZNOSCI=1` skips the check. A Konsole of a different version than the `kxmlgui/*.rc` copies
  (`kxmlgui/KONSOLE_WERSJA`) gets a warning and the toolbar step is skipped. When started from Konsole, the installer does
  not close it (it clears the saved window layout itself once you close the last window); after an error halfway through it
  says what it did, and `konsole-deck/uninstall.sh` reverts the state. The **non-Steam "konzoleto" shortcut** in the Steam
  library (for Game Mode; the pad layout is assigned only to it) is created with your consent: a y/N question in the
  terminal, and without a terminal (Butiko) only with `KONZOLETO_SKROT=1` or the file `~/.config/konzoleto/skrot-konsole`.
  The installer then records the intent, and the shortcut is added by the Steam restart that the `konzoleto-uklad` service
  performs anyway (Steam keeps `shortcuts.vdf` in memory; backup of the file: `shortcuts.vdf.konzoleto-bak`), in the same
  window as the layout assignment; the intent disappears once the shortcut has a layout.
  **The rename.** Until release 0.3.3 the shortcut was called "Konsole". A shortcut created by konzoleto gets the new
  name at that same Steam restart, without a question: only the name changes, while the number of the shortcut, the pad
  layout, the artwork and the settings stay (until the restart it works under the old name). A "Konsole" shortcut you
  added by hand keeps its name; if it has a pad layout of its own, that stays too, and a "konzoleto" shortcut with ours is
  added next to it. To give it the name "konzoleto" and our layout (the previous one is backed up and comes back on uninstall), run
  `bash konsole-deck/steam-input/uklad.sh shortcut-take-over` (it happens at the next Steam restart), or rename it in
  the shortcut's Properties in Steam and install again.
  The **artwork of the shortcut** (portrait and wide cover, hero, logo, icon from `art/`) is copied to
  `userdata/<account>/config/grid/` right away, without closing or restarting Steam; it shows up after Steam's next
  ordinary restart. Images from another source stay (one line in the installer output); to take over:
  `bash install.sh art --take-over` (the previous file is kept next to it as `*.konzoleto-bak`), to remove your own:
  `bash install.sh art --uninstall`.
- **The font.** The Konsole profile uses "FantasqueSansM Nerd Font Mono" (Fantasque Sans Mono patched by Nerd Fonts, SIL OFL 1.1 licence:
  it allows downloading and redistribution). The repo does not contain it. When the font is not in the system, the installer **asks**
  (y/N in a terminal; without a terminal, e.g. in Butiko, only with `KONZOLETO_CZCIONKA=1`) and downloads the pinned package from the
  Nerd Fonts releases (version, address and SHA256 checksum in `konsole-deck/CZCIONKA_PRZYPIETA`; the checksum is verified before
  unpacking). From the package it unpacks only the four files of the Mono variant plus `OFL.txt` and `README.md` (the licences) into
  `~/.local/share/fonts/konzoleto/`, refreshes the fontconfig cache and never overwrites other people's files. Without consent (or
  without a network) the installation goes on with a warning: Konsole will use a fallback font and Nerd Font icons may look like empty
  boxes; you can add the font later with `bash install.sh czcionka`. `bash install.sh czcionka --uninstall` (and `install.sh deck
  --uninstall`) removes only the files the installer put there. `doctor` shows whether the font is "installed by konzoleto",
  "system" or missing.
- **The theme.** The "Deck" profile is dark (Tokyo Night); `bash install.sh theme light` switches it to the light Tokyo
  Night Day, `theme dark` back (without a terminal: `KONZOLETO_THEME=light`). `theme auto` turns on **sunilo**: light by day, dark by
  night, by hours (`--hours 07:00-19:00`, the default) or by sunrise and sunset (`--location 52.23,21.01`; calculated on the
  Deck, nothing is sent). `install.sh deck` asks about the theme once, in a terminal. The choice survives updates. Details, origin
  and licences of the schemes: `konsole-deck/README.md` (in Polish), `konsole-deck/colorschemes/NOTICE.md`.
- **Diktilo and Butiko.** They belong to the vaporilo family, but are separate programs with their own licences; the repo contains
  none of their files. The installer asks about Diktilo first: in a terminal it describes what it does (records the microphone after a tap of View, reads the pad buttons, types text, runs in the
  background, downloads a 574 MB speech model or sends recordings to a server you name) and asks for consent; Enter = no. It
  downloads the version pinned in `wspolne/COMPANIONS_PINNED` and checks its SHA256 before using it. Without a terminal only with
  `KONZOLETO_DIKTILO=1` (recognition on this device); `KONZOLETO_DIKTILO=0` = do not ask. An existing Diktilo is never touched.
  `install.sh deck --uninstall` removes only a Diktilo installed from here and not updated by anything else; its settings, history and
  model stay. **Butiko** is part of the ordinary installation: `install.sh deck` downloads it (82 MB, with the same checksum check)
  without a separate question, and it lists konzoleto at once. `--no-butiko` or `KONZOLETO_BUTIKO=0` skips it; you then update
  konzoleto by running the install command again. A Butiko shortcut in the Steam library is made only when you agree to the
  "konzoleto" shortcut. An existing Butiko is never touched, and `install.sh deck --uninstall` leaves it
  (`install.sh butiko --uninstall` removes it).
- **One command (installation, update, repair).** On the Deck, in Konsole in Desktop Mode:

  ```bash
  curl -fsSL https://raw.githubusercontent.com/sypianski/konzoleto/master/bootstrap.sh | bash
  ```

  Without arguments the script recognises SteamOS, picks the Deck side and hands the terminal to the installer, so the
  installer asks its questions as it does when started by hand: the theme, where the agents run (herdr), the three consents to Steam client changes, downloading
  the font (when it is missing), the "konzoleto" shortcut in the Steam library and Diktilo. Consents can be refused and the choice for the agents can wait.
  The same command also installs the pad daemons `salto` and `rado` and Butiko (no questions, no sudo; an existing one from
  another source is left as it is). Skipping has a price: with `install.sh deck --no-daemons` scrolling with the left stick
  and switching apps with L4/R4 do not work, with `--no-butiko` you update konzoleto by running the install command again. It ends
  with one screen: what was done, what was not (and why, for each daemon too) and the next commands. Outside a Deck the same command installs
  nothing and only tells you which target to add.
  `install.sh deck` does the same as the konzoleto, Menuo, Salto and Rado entries of Butiko together (files, the layout
  with a deferred restart, the daemons, Butiko entries and markers if Butiko is present). With an explicit target the script asks nothing (for automation); the same by hand, with
  the questions in the terminal:

  ```bash
  curl -fsSL https://raw.githubusercontent.com/sypianski/konzoleto/master/bootstrap.sh | bash -s -- deck
  git clone https://github.com/sypianski/konzoleto.git ~/src/konzoleto && bash ~/src/konzoleto/install.sh deck
  ```

- **From another machine over ssh** (a fallback, when the Deck is on the network):
  `bash konsole-deck/steam-input/install-layout.sh` installs the layout and restarts Steam immediately. Butiko will later recognise that the layout is already
  applied and will not restart Steam a second time.

### Machine running herdr (menus and wheels)

The herdr side lives where herdr does: on your host, on the author's VPS, or in local mode on the Deck itself
(`install.sh herdr-lokalnie` then does both herdr and this step). Butiko does not cover it. The scripts are
symlinks into the repo, so an update is a `git pull` in the clone (new scripts: run `install.sh host` again):

```bash
git clone https://github.com/sypianski/konzoleto.git ~/src/konzoleto
bash ~/src/konzoleto/install.sh host --dry-run   # what will be linked into ~/.local/bin
bash ~/src/konzoleto/install.sh host
```

**Key chords in herdr.** The `ctrl+alt+…` shortcuts and the F keys from the pad layout are bound to popups by the pad part
of the herdr config: `herdr/config-pad.toml` (`[[keys.command]]` blocks calling `herdr-menu`, `herdr-kolo`,
`herdr-zadania`… and `ctrl+alt` chords attached to built-in actions). herdr has no include mechanism, so `install.sh host`
writes it into your config (`HERDR_CONFIG`, by default `~/.config/herdr/config.toml`): blocks between the markers
`# >>> konzoleto` / `# <<< konzoleto` at the end of the file, chords appended to the arrays in `[keys]`; your settings stay,
older copies of the same blocks are replaced. Before any change two backups are made: `config.toml.bak-konzoleto` (the state
before the last change) and `config.toml.bak-konzoleto-orig` (the first one, never overwritten). Bindings of yours that ours
replace wait in `config.toml.konzoleto-replaced` and come back when you uninstall. Every
installation overwrites that block: do not edit it by hand. Put your own bindings outside the markers or into the overlay
(`~/.config/konzoleto/config-pad.toml`, section "Your own changes and updates"). Manually:
`python3 herdr/lib/konfig_herdr.py scal|usun|sprawdz ~/.config/herdr/config.toml` (`scal` = merge, `usun` = remove,
`sprawdz` = check).

### Changes to the Steam client

Three things go beyond Konsole and touch Steam itself, so they are **optional and each needs its own consent**
(`wspolne/zgoda.sh`, state in `~/.config/konzoleto/zgoda-steam`). Without consent none of them happens, and at the end the
installer says what is missing because of that and how to give consent.

| consent | what it changes | why | without it |
|---|---|---|---|
| `debug` | the file `~/.local/share/Steam/.cef-enable-remote-debugging`: from its next start Steam listens on `127.0.0.1:8080` (CEF remote debugging, local only); enables the `frapo` daemon and lets the `salto` daemon tell the Steam interface which app is on top | a tap of ≡ in Konsole opens the on-screen keyboard; after switching with L4/R4 the keyboard lands in the right app | ≡ does not open the keyboard (Steam + X still does), `frapo` is disabled; `salto` switches apps but does not contact Steam. Risk with consent: any program on the Deck can control the Steam interface through this port |
| `latki` | patches to client files (`apply_neptune.py`): `controller_base/basicui_neptune.vdf` and `basicui_gamepad.vdf` (≡ hides the keyboard, D-pad = arrows), `steamui/sp.js` or `chunk~*.js` (a "Paste" key = Ctrl+Shift+V), the keyboard position in `localconfig.vdf`; backups of the originals `*.konsole-bak` next to them | a convenient on-screen keyboard in Konsole | the Steam keyboard stays as it is |
| `restart` | the `konzoleto-uklad` service restarts Steam by itself (with a notification first) when there is a new pad layout or patches to apply and nothing is open in Game Mode | updates without manual work | the layout waits ("waiting for a Steam restart" in `status` and `doctor`), you apply it yourself: `bash ~/.config/konsole-deck/steam-input/uklad.sh teraz` |

The pad layout (Steam Input configsets) and the "konzoleto" shortcut (a separate consent, above) are not part of these three.

- **How to give or withdraw consent.** In a terminal the installer asks (y/N), with a description of the changes, when
  there is no decision yet. Later `bash install.sh steam-zgoda` shows the state and lets you change each one (without a
  terminal: `bash install.sh steam-zgoda debug=tak latki=nie restart=nie`). Butiko (no terminal) takes consent from
  `KONZOLETO_STEAM_ZGODA=debug,latki,restart` or from the saved file. Withdrawing `debug` removes the flag right away (if
  konzoleto created it; someone else's stays) and disables `frapo`; withdrawing `latki` stops applying
  patches (the ones already applied go away with a Steam update or on uninstall).
- **Existing installations.** A Deck on which konzoleto already applied the patches (their `*.konsole-bak` backups are there),
  but which has no consent file, gets consent to all three at the update (with a message), so nothing stops working. The
  remote debugging flag alone is not consent: Decky Loader, for one, creates it too.
- **Reverted patches.** Every few weeks a Steam client update restores the original files. `apply_neptune.py stan`
  recognises this by the patch markers and the backups (`nałożone | cofnięte | nigdy | nie dotyczy` = applied | reverted |
  never | n/a); `install.sh status` and `install.sh doctor` show it. With the `latki` consent a konzoleto update and the
  `konzoleto-uklad` service (started at login) reapply the patches at the next Steam restart — once per Steam build, so
  that a patch that does not fit a new build does not restart Steam over and over.
- **Uninstalling** removes all of this (below).

### Uninstalling

**With one click:** in Desktop Mode choose "Uninstall konzoleto" in the application menu (`wspolne/uninstaller.sh`; the installer
puts the item there). It first shows what goes and what stays, and every default answer is "no". When Steam is running it asks
whether to close it (that also closes running games); without your consent it removes the rest, and the menu item stays so
that you can finish. It asks separately about your settings in `~/.config/konzoleto`, about Butiko (when konzoleto installed it) and about the clone `~/src/konzoleto`; it never
deletes a clone with files, changes or unpushed commits of yours. Butiko then shows konzoleto as not installed.

**With a command, without questions:** `install.sh deck --uninstall` reverts everything on the Deck: the `konzoleto-uklad` and `frapo` services (disabled and
removed), the remote debugging flag (only if konzoleto created it), the consent file and the prepared layout files, and
with Steam **closed** also the client files from the `*.konsole-bak` backups (the backups are deleted afterwards), the pad
layout in Steam Input (templates and configset entries; other entries stay) and the "konzoleto" shortcut (the backup
`shortcuts.vdf.konzoleto-bak` stays). The shortcut artwork installed by konzoleto is removed right away (images from
another source or changed since stay; a file from before a take-over comes back from its backup). It neither closes nor restarts Steam: when Steam is running it says what is left to
finish — then close Steam (Desktop Mode → Steam → Exit) and run `bash konsole-deck/uninstall.sh` again (the second run touches only Steam's files).
`install.sh host --uninstall` reverts the herdr side. The `salto` and `rado` daemons go with `deck --uninstall` (or separately: `install.sh salto --uninstall`), but only when konzoleto installed them; an installation from another source is never touched by removal. Other people's files overwritten
during installation come back from the backup in `~/.local/state/steamdeck/<component>/` (that directory name stays from
the old repo, so that existing installations do not lose their backups), and so do your previous Konsole settings (default profile, tabs, bars); the pad layout state is in
`~/.local/state/steamdeck/konsole-deck-uklad/`.

## Your own changes and updates

The repo ships neutral defaults, and everything of your own lives **outside it, in the overlay `~/.config/konzoleto/`**.
An update (`git pull` in the clone, "Update" in Butiko) changes only the files of the repo, so it never touches the overlay
and there is nothing to resolve.

**Lookup order** of every data file, the same in bash (`herdr/lib/sciezki.sh`) and in Python
(`herdr/lib/konzoleto_sciezki.py`); the first one that exists wins:

1. the environment variable (the column below),
2. `~/.config/konzoleto/<file>`: your overlay,
3. `<repo>/private/<file>`: an overlay kept inside the clone. The author does this in the working repo; the public release
   does not contain that directory. `KONZOLETO_PRIVATE_DIR` points at another one,
4. `<repo>/herdr/<file>`: the default.

| File | Variable | What it holds |
|---|---|---|
| `menu.tsv` | `HERDR_MENU_LIST` | the items of the menu under B and the wheel fields (the format is in the file's header) |
| `menu-ikony.tsv` | | item icons; looked for next to the chosen list first |
| `skroty.tsv` | `HERDR_SKROTY_TSV` | numbered prompts for keyboard shortcuts of your own: `herdr-menu skrot N` in the overlay's `config-pad.toml` |
| `kimi-mapa.tsv` | `HERDR_KIMI_MAPA` | equivalents of the `/` commands in a pane running Kimi Code |
| `agents.tsv` | `HERDR_AGENTS_TSV` | the AI agents in the "start an agent" popup and their commands (the format is in the file's header) |
| `project-categories.tsv` | `HERDR_PROJECT_CATEGORIES` | the category directories of the new-project wizard |
| `profile-urzadzen.tsv` | `HERDR_PROFILE_TSV` | the herdr sidebar layout per device |
| `urzadzenia.tsv` | `HERDR_URZADZENIA_TSV` | device addresses; only in an overlay, the repo has just an example |

**Language.** The default `menu.tsv` and `skroty.tsv` have English twins (`menu.en.tsv`, `skroty.en.tsv`); the scripts pick
the version at the moment of use: `KONZOLETO_LANG=pl|en`, the file `~/.config/konzoleto/lang`, then `LANG` (any language
other than Polish = English). The popup texts are chosen the same way (the cheat sheet under ≡, the menu, confirmations;
the English cheat sheet descriptions are in `herdr/sciagawka.en.tsv`, a missing row falls back to the Polish one).
**Your own files are not translated**: labels and prompts stay as you wrote them.

**The easiest way: a prompt for your agent.** The default menu assumes Claude Code and English or Polish. `bash install.sh customize`
(on the machine that runs herdr) shows a prompt ([`wspolne/customize-prompt.md`](wspolne/customize-prompt.md)) with which the agent
looks at the agents and skills you use, asks a few questions, shows a plan and, after your yes, fits the menu to you; if you want, it
also translates the menu and the konzoleto skills into your language. It changes only the overlay files and those skills, and backs
them up first. The command also asks whether to start an agent with the prompt right away (default "no").

**Your own menu.** Copy the default list into the overlay and edit the copy:

```bash
mkdir -p ~/.config/konzoleto && cp herdr/menu.en.tsv ~/.config/konzoleto/menu.tsv    # the Polish one: herdr/menu.tsv
```

From then on your list is used as a whole (the files are not merged), so you add new items from repo updates yourself;
`diff ~/.config/konzoleto/menu.tsv herdr/menu.en.tsv` shows the differences. The wheel sets `prompty`, `komendy`, `praca`
and `sesja` have to stay in it: the pad layout opens them.

**Variants under X and Y.** A field of the prompts and commands wheels can hold three items: tilt the stick and press A, X or Y (the
popup shows what each button sends). In the list these are the sets with `+X` and `+Y`, e.g. `prompty+X`; `-` leaves a button without one.

**Add-ons: your own scripts and shortcuts.** An overlay may carry a `bin/` directory and a `config-pad.toml` file:

- `~/.config/konzoleto/bin/*`: `bash install.sh host` links them into `~/.local/bin` together with the scripts of the repo.
  A script with the same name as one in the repo replaces the repo's version. An overlay script finds the libraries like
  the repo's scripts do, through `../lib` (the installer creates the link `~/.config/konzoleto/lib`).
- `~/.config/konzoleto/config-pad.toml`: your own `[[keys.command]]` blocks (nothing else). The installer writes them into
  the herdr config in a separate block `# >>> konzoleto-overlay` … `# <<< konzoleto-overlay`; a binding with the same `key`
  as one in the repo replaces the repo's binding. A file with an error is skipped with a message and the rest of the
  installation goes through.
- `~/.config/konzoleto/hooks/EVENT`: your own hooks, described below; they work at once, without installing anything.
- After adding, renaming or removing a script or a binding, run `bash install.sh host` again.
  `bash install.sh host --uninstall` removes the links and both blocks; it never deletes the overlay's files.

**Skills.** `install.sh host` asks once (default "no") whether to add four skills for Claude Code to `~/.claude/skills`;
`bash install.sh skills` installs them later:

- `delegate` hands a task to a new session: the agent writes the task file, the script opens a herdr tab and starts the session,
- `decide` walks you through open decisions one at a time, each with a short brief and a recommendation,
- `orchestrate` works through a [Backlog.md](https://github.com/MrLesk/Backlog.md) task list: it hands the tasks to sub-agents and
  checks the results (needs the `backlog` program),
- `queue` puts a command that needs you into the queue (see "Command queue" above). Installed the skills before there was a queue?
  Run `bash install.sh skills` again to get it.

A skill installed from here gets an item in the default menu under B and a field in a wheel (`herdr/skills-menu.tsv`); to a list of your own
(`~/.config/konzoleto/menu.tsv`) you add it yourself. Do you already have a skill of your own with such a name? It stays as it is
and the installer asks what the menu item should start: your skill, ours (installed next to it, e.g. as `/konzoleto-decide`) or nothing
(the default). To choose again, run `bash install.sh skills` once more. A skill
you have changed stays too, also when uninstalling (`bash install.sh skills --uninstall`).

**Your own hooks.** An executable file in `~/.config/konzoleto/hooks/` named after an event plugs in your program where konzoleto
does not know your hardware or tools:

| Hook | When and with what |
|---|---|
| `open-link` | opens one link (the argument) on the Deck; without it the default browser does |
| `open-file` | opens one PDF/EPUB/DjVu file (the argument) on the Deck. When herdr runs on another machine than Konsole, "Open on the Deck" without this hook only tells you about it |
| `link-target` | prints `mac SSH-ALIAS` when links should open on a Mac now; no output = on the Deck |
| `menu-action` | a menu item `herdr:NAME` that konzoleto does not know: the argument is the name, the environment has `HERDR`, `PANE`, `WS`, `TAB`, `CWD`; exit code 127 = not my name |
| `sidebar-changed` | after the width or the profile of the herdr sidebar changed |
| `window-env` | prints `NAME=value` lines: the environment of a window in which konzoleto is about to type a command (e.g. starting an agent). Useful when your shell opens a menu of its own at the start |

**Back to the previous conversation.** `herdr-wroc` switches between the last two conversations with an agent. The installer does
not turn it on: the history is kept by the program `herdr-fokus-historio`, which has to run all the time, and the shortcut is your
choice. The service (`~/.config/systemd/user/herdr-fokus-historio.service`, then
`systemctl --user enable --now herdr-fokus-historio`):

```ini
[Service]
ExecStart=%h/.local/bin/herdr-fokus-historio
Restart=on-failure

[Install]
WantedBy=default.target
```

and the binding in the overlay's `config-pad.toml` (then `bash install.sh host`):

```toml
[[keys.command]]
key = "f8"
type = "shell"
command = "$HOME/.local/bin/herdr-wroc"
```

**Fork.** Changes to the scripts themselves or to the pad layout belong in your own fork, installed from there:
`KONZOLETO_REPO=<fork address> bash bootstrap.sh deck` (or `host`). When installing through Butiko, also change the `repo`
field of the entries in `butiko/apps.d/*.toml` of the fork. An entry with `channel = "tags"` follows the `vX.Y.Z` tags of
the fork (with no tag at all Butiko reports that there are no releases); without that field it follows the branch named in
`branch`. The overlay in `~/.config/konzoleto/` works with a fork the same way.

**Device data** lives only in `~/.config/konzoleto/` as well:

- `urzadzenia.tsv` (source ssh address → device name, for example a tailnet address; template:
  `herdr/urzadzenia.przyklad.tsv`): a fallback way for `herdr-urzadzenie` to recognise the Deck or a Mac. The main way is
  the `LC_URZADZENIE` variable set through `SetEnv` in the client's `~/.ssh/config`. An unknown device gets the `ogolne`
  ("general") profile from `profile-urzadzen.tsv`, and when that is missing too, the herdr configuration is left unchanged.
  The installer does not turn the detection on: run `herdr-urzadzenie` from your shell's start file on an ssh login. Without it
  every use of a shortcut counts as a use from the Deck in the cheat sheet's learning.
- `link-apps.tsv` (optional; columns: name, regular expression, program): links matching the expression get a group of their
  own, "Open in <name>", in the "tools" list and go to that program instead of the browser. The first parenthesised group,
  when there is one, names the item (the same item under two addresses is listed once).
- The Deck's ssh alias is `deck` (the `KONZOLETO_DECK_HOST` variable changes it for `herdr-menu` and `herdr-wklej`; the
  `install-layout*.sh` scripts take `DECK`).

## What leaves your device

konzoleto itself sends nothing. Two things do go out, both only when you trigger them: the prompts you send to your AI agent, and the
"name windows" shortcut (`prefix+k`, `herdr-nomizilo`), which passes the last lines of each tab's screen (at most 1800 characters
per tab) to Claude through your own `claude` command to get one-word names.

## Reporting problems

Something not working? Start with `doctor`: it checks the installation (read-only, it changes and enables nothing) and says
what to do.

```bash
bash install.sh doctor              # output on screen; exit code 1 only on an error
bash install.sh doctor --raport     # a markdown block to paste into an issue
```

On the Deck run it in the repo clone (usually `~/src/konzoleto`), on the herdr machine in its clone.

**What it checks.** The konzoleto version and the clone's commit, SteamOS and Konsole (compatibility with the `kxmlgui`
toolbar copies), Steam (version, CEF remote debugging, reverted on-screen keyboard patches), the services `konzoleto-uklad`,
`frapo` (the daemon handling a tap of ≡: the on-screen keyboard) and the pad daemons (`salto`, `rado`), the
`input` group and access to `hidraw`, the microphone, the font, dependencies (the same as in `status`), the pad layout,
herdr (whether it responds, whether the `herdr-*` scripts are linked) and the device names from `urzadzenia.tsv`. Each
check ends with a result of OK / UWAGA (warning) / BŁĄD (error) / nie dotyczy (not applicable, for example on a machine
without a Deck) and one "what to do" line.

**What the report (`--raport`) contains.** Only the results of the checks above: versions, service states and short
descriptions. It is anonymized automatically: the home path becomes `~`, the user name and host name are hidden, IP and MAC
addresses and tokens are replaced with `<ukryte>` ("hidden"); from `urzadzenia.tsv` only device names are included, never
addresses. It does **not** contain configuration file contents, keys or shell history. Still, review it before sending (the
first line of the report says so). A copy is saved to `~/.local/state/konzoleto/doctor-raport.md`.

**Where to report.** [Repository issues](https://github.com/sypianski/konzoleto/issues) — the "Bug report" form has a
field for the `doctor` report (templates: `.github/ISSUE_TEMPLATE/`, bilingual).

There is no report button inside the apps (Butiko, Konsole) yet; that is a separate task.

## What the repo deliberately does not contain

- **The font FantasqueSansM Nerd Font Mono** (SIL OFL 1.1): it is not in the repo; the installer downloads it with consent from the
  Nerd Fonts releases (see "Installation and updates").
- **The other daemons that read the pad from hidraw** (separate projects): `diktilo-deck` (dictation with
  a tap of View and voice feedback with L4+R4). The theme switcher `sunilo` is in `konsole-deck/sunilo/`. `salto` and `rado` are part of this repo from
  this release on (`daemons/`).
- **The herdr configuration outside the pad part:** the rest of `config.toml` (prefix, theme, your own shortcuts), the
  systemd units and the map of project icons (a bash file named in the overlay's `icon-map.path`; without it the project
  wizard does not ask for an icon).
- **Programs the scripts use when they are there:** `herdr` itself and `herdr-gen` (proposes names and icons in the project
  wizard, in `~/.local/bin`; without it those fields are gone).
- **Backlog and decisions.** The `TASK-N` and `PC-NNN` markers in comments and the README are numbers from the backlog of
  the `steamdeck` repo (among others, TASK-11…16 are the history of the menu and the pad layout). They stayed there.

## Tests

```bash
python3 -B -m unittest discover -s tests -v
```

They check that the generators reproduce all 8 `controller_*_konsole.vdf` files byte for byte, that herdr's data paths
resolve identically in bash and Python on all four levels (variable, `~/.config/konzoleto`, `private/`, default), that the
default menu is complete in Polish and in English (wheels, icons, shortcuts), that overlay add-ons are linked, merged and
removed again, that the scripts pass a syntax check, and, on a mock Deck (a temporary `HOME`,
stubs of `systemctl`, `xprop`, `pgrep`): that the pad layout is applied only after a change and only at a safe moment,
without `proba/`, that a Steam left hanging after `steam -shutdown` is finished off (TERM, then KILL) rather than left
without an interface, and that the Butiko recipe installs the `apps.d` entries and moves the markers when redirecting from
`steamdeck`. The pad cheat sheet (`herdr/sciagawka.tsv`) must cover every `gen_deck.py` binding with the same keys, and
each of its tabs must fit on the card on the Deck (82 × 26) and in full screen (103 × 30) without scrolling or clipping;
the shortcut learning (`herdr/lib/sciagawka.py`) counts only log entries from the Deck since the last reset, mastered ones
go to a separate tab, the cheat sheet opens on the tab matching the pane, and every "zdarzenie/…" counter has a script
that records it; the popup closes with a second F1, but not with key autorepeat (a popup in a pseudo-terminal).
Separate files check: the pad chords (each one is bound in herdr or explicitly handled elsewhere, and none is a default
Konsole shortcut, `test_pad_shortcuts.py`), the command without arguments and the closing summary (`test_bootstrap.py`),
the theme (`test_theme.py`), the wheel title in both languages (`test_wheel_title.py`), the popup texts in Polish
and English with footers that fit a narrow popup (`test_popup_texts.py`), empty and damaged lists, hooks, the usage log and closing
panes (`test_herdr_popups.py`), the project wizard (`test_nowy_projekt.py`; its run in a pseudo-terminal needs the module `pyte` and is
skipped without it, while `KONZOLETO_TESTS_STRICT=1` makes its absence an error), the artwork of the "konzoleto" shortcut
(`test_shortcut_art.py`), its rename from "Konsole" (`test_shortcut_rename.py`), that Python started by the scripts loads no modules
from the working directory (`test_python_isolation.py`), and the pad daemons: their logic,
installation and removal, the "somebody else's installation is left alone" rule and the Butiko entries (`test_daemons.py`).
The suite runs on the neutral defaults; checks of the content of a `private/` overlay are skipped when there is none.
**They do not check** behaviour on a live Deck (gamescope, a Steam restart) or popups in a live herdr.

## Licence

The source code of konzoleto is available to everybody: you may read it, run it, change it and pass it on under the
[PolyForm Noncommercial License 1.0.0](LICENSE), that is, for noncommercial purposes. The text of the licence is in
`LICENSE`, unchanged from the original.

- **Additional permission from the author** ([ADDITIONAL-PERMISSION.md](ADDITIONAL-PERMISSION.md)): you may use
  konzoleto as your terminal for paid work too. Selling konzoleto, or products or services based on it, stays reserved;
  that needs a separate licence from the author.
- **Contributions** ([CONTRIBUTING.md](CONTRIBUTING.md)): accepted only with a statement that the contributor grants the
  owner of the project the right to use the contribution commercially as well.
- **Parts from other projects keep their own licences.** Colour schemes: Tokyo Night and Tokyo Night Day (Apache 2.0),
  Catppuccin Mocha (MIT); see `konsole-deck/colorschemes/NOTICE.md`. The files `konsole-deck/kxmlgui/*.rc` are adapted
  copies of the interface definition files of Konsole (GPL version 2 or later); see `konsole-deck/kxmlgui/NOTICE.md`.
  The font, herdr and Diktilo are not in the repo: the installer downloads them, after a yes, from their own releases, under their own licences.

