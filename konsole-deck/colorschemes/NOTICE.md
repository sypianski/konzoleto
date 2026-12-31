# Colour schemes: origin and licences

The `*.colorscheme` files in this directory are Konsole renderings of colour palettes made by other people.
The files themselves were written by hand for this project; the palettes (the colour values) come from the
projects below.

| File | Palette | Source | Licence |
|---|---|---|---|
| `TokyoNight.colorscheme` | Tokyo Night, variant "night" | [folke/tokyonight.nvim](https://github.com/folke/tokyonight.nvim) by Folke Lemaitre, after the Visual Studio Code theme Tokyo Night by enkia (MIT) | Apache-2.0, text in `LICENSE.Apache-2.0` |
| `TokyoNightDay.colorscheme` | Tokyo Night, variant "day" | the same project | Apache-2.0, text in `LICENSE.Apache-2.0` |
| `CatppuccinMocha.colorscheme` | Catppuccin Mocha | [catppuccin/konsole](https://github.com/catppuccin/konsole) | MIT, text below |

What was checked (December 2026) and what was not:

- `TokyoNight.colorscheme`: every colour equals the "night" palette of tokyonight.nvim.
- `TokyoNightDay.colorscheme`: background, foreground and 15 of the 16 terminal colours equal the "day" palette of
  tokyonight.nvim; `Color0` (233,233,237) differs from upstream (#b4b5b9), and the file is not a copy of upstream's
  `extras/konsole/tokyonight_day.colorscheme`. Which upstream version the values were taken from is not recorded:
  origin of this one file to be confirmed (pochodzenie do potwierdzenia).
- The repository licence of tokyonight.nvim is Apache-2.0; some generated files in its `extras/` name MIT in their
  header. The stricter reading (Apache-2.0, with the licence text shipped here) is used.
- `CatppuccinMocha.colorscheme`: the colours equal the Mocha scheme of catppuccin/konsole.

## Catppuccin (MIT)

MIT License

Copyright (c) 2021 Catppuccin

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
