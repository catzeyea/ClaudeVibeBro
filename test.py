#!/usr/bin/env python3
"""Selbsttest ohne Netz:  python3 test.py"""
import json
import sys

sys.dont_write_bytecode = True
from install import patch, unpatch
from vibe import EXPIRE, bro_there, pack, unpack

A, B, NOW = "a" * 32, "b" * 32, 1_790_000_000
ME, BRO = "1" * 16, "2" * 16
wire = lambda *m: [json.dumps({"event": "message", "message": x}) for x in m]

good = pack(A, BRO, NOW, True)
assert unpack(A, good, NOW) == (BRO, NOW, True)
assert unpack(B, good, NOW) is None                              # falscher Raum
assert unpack(A, good.replace(" 1 ", " 0 "), NOW) is None        # manipuliert
assert unpack(A, good, NOW + EXPIRE) is None                     # abgelaufen
assert bro_there(A, ME, wire(good), NOW)
assert not bro_there(A, BRO, wire(good), NOW)                    # man selbst zaehlt nicht
assert not bro_there(A, ME, wire(good, pack(A, BRO, NOW + 1, False)), NOW + 1)
assert not bro_there(A, ME, ["kaputt", "[]", "1", '{"message": 5}', b"\xff"], NOW)

for cfg in ('{\n  "modules-left": [\n    "a"\n  ]\n}', '{"modules-left": []}',
            '[{\n  "modules-left": ["a"]\n}, {\n  "modules-left": ["b"]\n}]'):
    new = patch(cfg)
    json.loads(new)
    assert new.count('"custom/vibebro"') == 2 * cfg.count("modules-left")
    assert patch(new) == new and unpatch(new) == cfg
assert unpatch('["a",\n "custom/vibebro"\n]') == '["a"\n]'
assert patch('// "modules-left": []') == '// "modules-left": []'
print("ok")
