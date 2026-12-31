# Interface definition files: origin and licence

`konsoleui.rc` and `sessionui.rc` are adapted copies of the interface definition (XMLGUI) files of
[Konsole](https://invent.kde.org/utilities/konsole), the KDE terminal emulator: `desktop/konsoleui.rc` and
`desktop/sessionui.rc` of the Konsole versions named in `KONSOLE_WERSJA` (the originals are identical in all of them). The copies hide the toolbars (`hidden="true"`) and switch off the shortcuts that collide with the pad
layout (the `<ActionProperties>` block marked "konzoleto").

These two files are not covered by the licence of konzoleto. They stay under the licence of Konsole, the GNU General
Public License, version 2 or (at your option) any later version; the text of version 2 is in `LICENSE.GPL-2.0`.
Konsole is copyright of its authors (KDE); see its repository for the list.

`default-shortcuts.tsv` is a table written for this project (the default shortcuts of Konsole, read from its source
code) and `KONSOLE_WERSJA` names the versions; both are part of konzoleto.
