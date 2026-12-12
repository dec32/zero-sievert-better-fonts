"""Read-only, targeted GameMaker bytecode disassembly for the local investigation.
Layout reference: UndertaleModTool UndertaleCode/Function/Variable models.
"""
import sys
import argparse
from pathlib import Path

import os

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.game.bytecode import read

game_dir = os.environ.get('GAME_DIR')
data_file = os.environ.get('ZS_DATA_FILE')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, help='Existing original/backup or candidate data; read only')
    parser.add_argument('--whole-root', action='store_true', help='Include all bytecode in a selected root')
    parser.add_argument('queries', nargs='+', help='Exact CODE name or game-script name')
    args = parser.parse_args()
    if args.data:
        data_file = str(args.data)
if not game_dir and not data_file:
    raise SystemExit('Set GAME_DIR to your local ZERO Sievert installation directory (containing data.win). Game files are not stored in this research folder.')
GAME = Path(game_dir).expanduser() if game_dir else Path(data_file).expanduser().parent
DATA_FILE = Path(data_file).expanduser() if data_file else GAME / 'data.win'
if not DATA_FILE.is_file():
    raise SystemExit(f'data.win input not found: {DATA_FILE}')
globals().update(read(DATA_FILE))

if __name__ == '__main__':
    for query in args.queries:
        for entry in entries:
            if entry[0] == query or entry[0] == 'gml_Script_'+query:
                disassemble(entry, whole_root=args.whole_root)
