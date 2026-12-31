# Pad daemons: salto and rado

[Polski](README.md)

Two small Python programs (standard library only) that read the Steam Deck's built-in controller straight from `hidraw`
and do what Steam Input cannot. The pad layout from `konsole-deck/` counts on them.

| daemon | buttons | what it does |
|---|---|---|
| **salto** | L4 / R4 (back paddles, a short hold of 0.12 s) | previous / next app in Game Mode, like Alt+Tab; the order of the apps is remembered. L4 + R4 together does nothing here (the chord is left free for another program). It also looks after the invisible pointer, so the mouse wheel does not land on the herdr sidebar |
| **rado** | R2 + left stick ↑/↓ in Konsole | mouse wheel at a pace that follows the tilt (Steam Input gives a constant pace) |
| | a tap of R2 in Konsole | sends `Ctrl+Alt+L` = jump to the agent that is waiting (`herdr-focus-top-agent`, bound in `herdr/config-pad.toml`) |

In desktop mode (no gamescope) both do nothing. Apps are closed from the Steam menu.

## Installing and removing

```bash
bash install.sh salto              # or: bash install.sh rado
bash install.sh salto --uninstall
```

`bash install.sh deck` installs both as optional steps (`--no-daemons` skips them), and in Butiko they are the entries
"Salto" and "Rado". Before any change the installer (`wspolne/daemon.sh`) checks the programs (`python3`, `systemctl`,
`xprop` for salto, `xdotool`), runs the daemon's logic tests on this machine's Python and checks that the daemon is not
already installed from another source. Then it writes `~/.local/bin/<name>.py` and the user service
`~/.config/systemd/user/<name>.service` (backing up whatever they overwrite: `wspolne/kopia.sh`, state in
`~/.local/state/steamdeck/<name>/`), enables it and starts it. Removal deletes those files and restores the backups.

**Privileges.** None: the installer does not use `sudo` and changes no groups or udev rules. On SteamOS the logged-in
user can read the controller's `hidraw` device (Steam's udev rules). On another system the installer only says what to
do when access is missing (the `steam-devices` package or the device's group) and changes nothing itself.

**Steam.** rado does not touch Steam. salto switches apps with a gamescope property and, **only with the "debug"
consent** (`bash install.sh steam-zgoda`, described in the main README, "Changes to the Steam client"), also tells the
Steam interface through CEF remote debugging (`127.0.0.1:8080`) which app is on top, so that the on-screen keyboard
lands in it. Without the consent the installer does not create the remote debugging flag and the daemon never contacts
CEF (it reads the consent file itself, so withdrawing the consent works at once). Without a terminal (Butiko) the
consent comes only from the `KONZOLETO_STEAM_ZGODA` variable or from the saved file.

## A daemon installed from another source

The same daemon must not run twice, and two installers must not both treat the same files as theirs. So when
`salto.py` / `rado.py` or their service are already in place and did not come from konzoleto (they are not on
konzoleto's list of files, or they changed since the installation), the installer **changes nothing** and exits with
code 3 and an explanation; `install.sh deck` reports it and goes on, and the daemon's entry is not written to the Butiko
list (`butiko/wpisy.sh`). Removal does not touch such an installation either. `bash install.sh status` and `doctor`
show the source.

Moving to the version from this repo is explicit:

```bash
bash install.sh salto --take-over
```

Taking over stops that service, puts its files in the backup and installs the version from konzoleto; `--uninstall`
restores the previous installation. If a store or another repo updates that one, switch its updates off there, or it
will overwrite this one.

## Settings

Optional TOML files, read when the service starts; a later file wins key by key, and a wrong key is skipped with a line
in the log (`journalctl --user -u salto`):

1. `~/.local/share/konzoleto/overlay/<name>.toml`: a copy of `private/<name>.toml` from the clone, written by the
   installer (the overlay; the public release has none);
2. `~/.config/konzoleto/<name>.toml`: your own file on the Deck. After a change: `systemctl --user restart <name>`.

**salto** (`salto.toml`):

| key | default | meaning |
|---|---|---|
| `osk_top` | `["konzoleto", "konsoleto", "Konsole"]` | apps (named as in Steam) that get the on-screen keyboard at the top |
| `sidebar` | `0.32` | fraction of the screen width taken by the herdr sidebar in Konsole; `0` = do not watch it |
| `park` | `[0.75, 0.5]` | where the invisible pointer is put (fractions of width and height) |
| `ext_pad` | `"8BitDo"` | part of the name of an external pad (evdev) whose `BTN_C` / `BTN_Z` buttons act as L4 / R4; `""` = no external pad |
| `ext_l4_macro` | `[307, 308, 310]` (8BitDo; `[]` with another `ext_pad`) | evdev button codes that pressed together mean "L4" (pads that send L4 as several buttons at once); `[]` = off |

**rado** (`rado.toml`):

| key | default | meaning |
|---|---|---|
| `[apps]` | `konsole = { r2 = true, rate_max = 35.0 }` | the whole list of apps the wheel works in: window class (its start, lower case) → whether R2 is needed and the top pace in notches/s |
| `tap_key` | `"ctrl+alt+l"` | the key sent on a tap of R2 (an `xdotool` name); `""` = no jump |
| `tap_app` | `"konsole"` | the window class the tap works in |
| `dead`, `dead_off`, `full`, `rate_min`, `gamma`, `tap_max` | constants in `rado.py` | tuning of the stick and of the tap time (`RADO_DEBUG=1` in the environment of the service logs how long each press of R2 lasted) |

Environment variables of the service: `SALTO_CONFIG` / `RADO_CONFIG` (one settings file instead of the above),
`SALTO_DISPLAY` (gamescope's X display, `:0` by default), `SALTO_CEF` (the remote debugging address, `127.0.0.1:8080`
by default).

## Tests

Each daemon has a dependency-free assert script next to it (`test_salto.py`, `test_rado.py`): the installer runs it on
the Deck before any change, and `tests/test_daemons.py` runs it in the repo's suite. The same file checks installation,
removal and the "somebody else's installation is left alone" rule on a fake Deck:

```bash
python3 -B daemons/salto/test_salto.py
python3 -B -m unittest discover -s tests -p 'test_daemons.py' -v
```

The daemons' code is entirely the project's own (the WebSocket framing is written by hand after RFC 6455, no
third-party libraries).
