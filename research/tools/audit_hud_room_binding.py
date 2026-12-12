"""Read-only independent check of HUD room-field versus engine-room bindings.

Usage: research/.venv/Scripts/python.exe research/tools/audit_hud_room_binding.py
  --data <VM/data.win-or-backup.win> --output research/.cache/room-reference/audit.json
No UndertaleModLib, patching, game launch, or save access is involved.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.bytecode import read as read_bytecode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--root', default='gml_GlobalScript_ux_hud', help='also accepts gml_GlobalScript_ux_quest_hud')
    args = parser.parse_args()
    reader = read_bytecode(args.data)
    root = next(e for e in reader['entries'] if e[0] == args.root and e[3] == 0)
    data, u, refs, signed = (reader[name] for name in ('data', 'u', 'refs', 'signed'))
    address, end = root[1], root[1] + root[2]
    writes, reads = [], []
    while address < end:
        word = u(address)
        op, type_ = word >> 24, (word >> 16) & 15
        size = 4
        if op in (0xc0, 0xc1, 0xc2, 0xc3, 0x84):
            size = 4 if type_ == 15 else 12 if type_ in (0, 3) else 8
            if type_ == 5 and refs.get(address) == 'room':
                reads.append({'offset': address - root[1], 'instance': signed(word & 0xffff, 16)})
        elif op == 0x45:
            size = 4 if type_ == 15 else 8
            if type_ != 15 and refs.get(address) == 'room':
                writes.append({'offset': address - root[1], 'instance': signed(word & 0xffff, 16)})
        elif op == 0xd9 or (op == 0xff and type_ == 2):
            size = 8
        address += size
    result = {'input': str(args.data.resolve()), 'sha256': hashlib.sha256(data).hexdigest(),
              'root': root[0], 'room_writes': writes, 'room_reads': reads,
              'struct_field_writes': sum(row['instance'] == -1 for row in writes),
              'engine_room_writes': sum(row['instance'] == -6 for row in writes),
              'engine_room_reads': sum(row['instance'] == -6 for row in reads)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
