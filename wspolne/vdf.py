"""Minimalne VDF-y Steama bez zależności (SteamOS nie ma modułu `vdf`).

Tekstowy VDF (układy Steam Input, configset): lista par (klucz, wartość),
bo klucze się powtarzają ("group", "preset", "binding").
Binarny VDF (shortcuts.vdf): 0x00 mapa, 0x01 string, 0x02 int32 LE, 0x08 koniec.
"""
import re
import struct
import zlib

# --- tekstowy -------------------------------------------------------------

_TOK = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])|//[^\n]*')


def loads(text):
    toks = [m.group(1) if m.group(1) is not None else m.group(2)
            for m in _TOK.finditer(text) if m.group(1) is not None or m.group(2)]
    pos = 0

    def obj():
        nonlocal pos
        out = []
        while pos < len(toks) and toks[pos] != '}':
            key = toks[pos]
            pos += 1
            if toks[pos] == '{':
                pos += 1
                val = obj()
                pos += 1  # '}'
            else:
                val = toks[pos]
                pos += 1
            out.append([key, val])
        return out

    return obj()


def dumps(pairs, depth=0):
    ind = '\t' * depth
    out = []
    for key, val in pairs:
        if isinstance(val, list):
            out.append(f'{ind}"{key}"\n{ind}{{\n{dumps(val, depth + 1)}{ind}}}\n')
        else:
            out.append(f'{ind}"{key}"\t\t"{val}"\n')
    return ''.join(out)


def get(pairs, key):
    """Pierwsza wartość pod kluczem albo None."""
    for k, v in pairs:
        if k == key:
            return v
    return None


def get_all(pairs, key):
    return [v for k, v in pairs if k == key]


def put(pairs, key, val):
    """Ustaw pierwszy klucz (albo dopisz)."""
    for p in pairs:
        if p[0] == key:
            p[1] = val
            return
    pairs.append([key, val])


# --- binarny (shortcuts.vdf) ----------------------------------------------

def bloads(data):
    def obj(i):
        out = []
        while data[i] != 0x08:
            typ = data[i]
            j = data.index(0, i + 1)
            key = data[i + 1:j].decode('utf-8')
            i = j + 1
            if typ == 0x00:
                val, i = obj(i)
            elif typ == 0x01:
                j = data.index(0, i)
                val = data[i:j].decode('utf-8')
                i = j + 1
            elif typ == 0x02:
                val = struct.unpack('<i', data[i:i + 4])[0]
                i += 4
            else:
                raise ValueError(f'nieznany typ VDF 0x{typ:02x} na pozycji {i}')
            out.append([typ, key, val])
        return out, i + 1

    pairs, _ = obj(0)
    return pairs


def bdumps(pairs):
    out = bytearray()
    for typ, key, val in pairs:
        out += bytes([typ]) + key.encode('utf-8') + b'\0'
        if typ == 0x00:
            out += bdumps(val)
        elif typ == 0x01:
            out += val.encode('utf-8') + b'\0'
        else:
            out += struct.pack('<i', val)
    return bytes(out + b'\x08')


def shortcut_appid(exe, appname):
    """Appid skrótu non-Steam (jak Steam ROM Manager): (unsigned, signed)."""
    top = (zlib.crc32((exe + appname).encode('utf-8')) & 0xFFFFFFFF) | 0x80000000
    return top, top - 2 ** 32
