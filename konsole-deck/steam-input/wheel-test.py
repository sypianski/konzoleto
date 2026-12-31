#!/usr/bin/env python3
"""Diagnostyka lewej gałki: liczy zdarzenia kółka myszy (SGR 1006) widziane przez terminal.

Uruchom w Konsole na Decku: python3 wheel-test.py. Skrypt sam prowadzi przez fazy (odliczanie, potem
lekko ↑, mocno ↑, lekko ↓, mocno ↓) i kończy się sam; q przerywa. Zapis: /tmp/wheel-test.log
(czas względem startu, kierunek, faza) i podsumowanie /tmp/wheel-test.summary.
"""
import os
import re
import select
import statistics
import sys
import termios
import time
import tty

LOG = "/tmp/wheel-test.log"
SUMMARY = "/tmp/wheel-test.summary"
SGR = re.compile(rb"\x1b\[<(\d+);\d+;\d+[Mm]")
PHASES = [("przygotuj się", 3.0), ("LEKKO w górę", 2.5), ("MOCNO w górę", 2.5),
          ("LEKKO w dół", 2.5), ("MOCNO w dół", 2.5)]


def main():
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    start = time.monotonic()
    ends, t = [], 0.0
    for name, dur in PHASES:
        t += dur
        ends.append((t, name))
    events = []  # (czas, kierunek, faza)
    buf = b""
    sys.stdout.write("\x1b[?1000h\x1b[?1006h")
    tty.setcbreak(fd)
    last_show, quit_ = 0.0, False
    try:
        while not quit_:
            now = time.monotonic() - start
            phase = next((n for e, n in ends if now < e), None)
            if phase is None:
                break
            r, _, _ = select.select([fd], [], [], 0.05)
            if r:
                chunk = os.read(fd, 4096)
                if b"q" in SGR.sub(b"", chunk):
                    break
                buf += chunk
                for m in SGR.finditer(buf):
                    b = int(m.group(1))
                    if b in (64, 65):
                        events.append((now, "up" if b == 64 else "down", phase))
                buf = buf[-32:]
            if now - last_show > 0.2:
                last_show = now
                n1 = sum(1 for e in events if now - e[0] <= 1.0)
                sys.stdout.write(f"\r\x1b[K{phase.upper():<20} ząbków/s: {n1:3d}  razem: {len(events)}")
                sys.stdout.flush()
    finally:
        sys.stdout.write("\x1b[?1006l\x1b[?1000l\r\n")
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    with open(LOG, "w") as f:
        for e in events:
            f.write(f"{e[0]:.3f} {e[1]} {e[2]}\n")
    lines = []
    for name, dur in PHASES[1:]:
        ts = [e[0] for e in events if e[2] == name]
        gaps = [round((b - a) * 1000) for a, b in zip(ts, ts[1:])]
        med = statistics.median(gaps) if gaps else None
        first = round(ts[0] - (ends[[n for _, n in ends].index(name) - 1][0]), 2) if ts else None
        lines.append(f"{name}: {len(ts)} ząbków, mediana odstępu {med} ms, pierwszy po {first} s, odstępy: {gaps[:25]}")
    with open(SUMMARY, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
