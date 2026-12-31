#!/usr/bin/env python3
"""Układ Steam Input „Konsole" dla DualSense (controller_ps5).

Konsole nie czyta pada, więc każdy przycisk zamieniamy na klawisz albo skrót
przydatny w terminalu. Trójkąt celowo zostaje bez przypisania: czyta go
demon diktilo (../../diktilo-deck) i włącza nim dyktowanie.

Wbudowany kontroler Decka nie dostaje tego układu — przy samym Decku jest
klawiatura ekranowa i trackpady z domyślnego szablonu Steama.

Wynik: controller_ps5_konsole.vdf obok tego pliku.
"""
import os

# wejście Steam → klawisze wciśnięte naraz (nazwy wg Steam Input)
FOUR_BUTTONS = {
    "button_a": ["RETURN"],           # ✕
    "button_b": ["ESCAPE"],           # ○
    "button_x": ["BACKSPACE"],        # □
    # button_y (△) wolny: dyktowanie
}
DPAD = {"dpad_north": ["UP_ARROW"], "dpad_south": ["DOWN_ARROW"],
        "dpad_east": ["RIGHT_ARROW"], "dpad_west": ["LEFT_ARROW"]}
RIGHT_STICK = {
    "dpad_north": ["LEFT_SHIFT", "PAGE_UP"],     # przewijanie historii ekranu
    "dpad_south": ["LEFT_SHIFT", "PAGE_DOWN"],
    "dpad_west": ["HOME"],                       # początek / koniec linii
    "dpad_east": ["END"],
}
SWITCHES = {
    "left_bumper": ["TAB"],                      # L1: dopełnianie
    "right_bumper": ["SPACE"],                   # R1
    "button_menu": ["LEFT_CONTROL", "U"],        # Create: wyczyść wpisaną linię
    "button_escape": ["LEFT_CONTROL", "R"],      # Options: szukaj w historii poleceń
}
L2 = ["LEFT_SHIFT", "TAB"]
R2 = ["LEFT_CONTROL", "C"]                       # przerwij


def bindings(values):
    lines = "".join(f'\n\t\t\t\t\t\t\t"binding"\t\t"{v}"' for v in values)
    return f'''
					"Full_Press"
					{{
						"bindings"
						{{{lines}
						}}
					}}'''


def inputs(mapping, prefix="key_press "):
    out = []
    for name, keys in mapping.items():
        out.append(f'''
			"{name}"
			{{
				"activators"
				{{{bindings([prefix + k for k in keys])}
				}}
			}}''')
    return "".join(out)


def group(gid, mode, body):
    return f'''
	"group"
	{{
		"id"		"{gid}"
		"mode"		"{mode}"
		"inputs"
		{{{body}
		}}
	}}'''


groups = [
    group(0, "four_buttons", inputs(FOUR_BUTTONS)),
    group(1, "dpad", inputs(DPAD)),
    group(2, "absolute_mouse", inputs({"click": ["LEFT"]}, "mouse_button ")),  # touchpad = mysz
    group(3, "dpad", inputs(DPAD)),                                            # lewa gałka = strzałki
    group(4, "trigger", inputs({"edge": L2})),
    group(5, "trigger", inputs({"edge": R2})),
    group(7, "dpad", inputs(RIGHT_STICK)),
    group(6, "switches", inputs(SWITCHES)),
]

vdf = f'''"controller_mappings"
{{
	"version"		"3"
	"revision"		"1"
	"title"		"Konsole"
	"description"		"Pad jako klawiatura terminala; trójkąt wolny dla dyktowania (konsole-deck/steam-input/gen.py)"
	"controller_type"		"controller_ps5"
	"major_revision"		"0"
	"minor_revision"		"0"{"".join(groups)}
	"preset"
	{{
		"id"		"0"
		"name"		"Default"
		"group_source_bindings"
		{{
			"0"		"button_diamond active"
			"1"		"dpad active"
			"2"		"center_trackpad active"
			"3"		"joystick active"
			"4"		"left_trigger active"
			"5"		"right_trigger active"
			"7"		"right_joystick active"
			"6"		"switch active"
		}}
	}}
	"settings"
	{{
		"left_trackpad_mode"		"0"
		"right_trackpad_mode"		"0"
	}}
}}
'''

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "controller_ps5_konsole.vdf")
with open(out, "w", encoding="utf-8") as f:
    f.write(vdf)
print(out)
