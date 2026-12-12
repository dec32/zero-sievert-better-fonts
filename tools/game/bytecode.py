"""Read-only GameMaker FORM/CODE/FUNC/VARI reader used by audits and research.

read(path) returns an independent decoded view. Importing this module does not
read game files or change the process environment. Layout references are the
retained UndertaleModLib model excerpts in research/sources/undertalemodlib/.
"""
import struct
from pathlib import Path


def read(path: Path) -> dict:
    data = Path(path).read_bytes()
    def u(p): return struct.unpack_from('<I', data, p)[0]
    def signed(v, bits): return v - (1 << bits) if v & (1 << (bits-1)) else v
    chunks = {}
    pos = 8
    while pos + 8 <= len(data):
        chunks[data[pos:pos+4]] = pos
        pos += 8 + u(pos+4)
    st = chunks[b'STRG']
    strings, names = [], {}
    for i in range(u(st+8)):
        off = u(st+12+4*i)
        text = data[off+4:off+4+u(off)].decode('utf8', errors='replace')
        strings.append(text)
        names[off+4] = text
    refs = {}
    def chain(name, count, address):
        for _ in range(count):
            assert 0 <= address < len(data)-8, (name, address)
            refs[address] = name
            address += u(address+4) & 0x07ffffff
    fn = chunks[b'FUNC']
    for i in range(u(fn+8)):
        off = fn+12+12*i
        chain(names[u(off)], u(off+4), u(off+8)-4)
    vr = chunks[b'VARI']
    for off in range(vr+20, vr+8+u(vr+4)-19, 20):
        chain(names[u(off)], u(off+12), u(off+16))
    co = chunks[b'CODE']
    entries = []
    for i in range(u(co+8)):
        off = u(co+12+4*i)
        start = off+12+signed(u(off+12), 32)
        entries.append((names[u(off)], start, u(off+4), u(off+16)))
    ops = {0x07:'conv',0x08:'mul',0x09:'div',0x0a:'rem',0x0b:'mod',0x0c:'add',0x0d:'sub',0x0e:'and',0x0f:'or',0x10:'xor',0x11:'neg',0x12:'not',0x13:'shl',0x14:'shr',0x15:'cmp',0x45:'pop',0x86:'dup',0x9c:'ret',0x9d:'exit',0x9e:'popz',0xb6:'b',0xb7:'bt',0xb8:'bf',0xba:'pushenv',0xbb:'popenv',0xc0:'push',0xc1:'pushloc',0xc2:'pushglb',0xc3:'pushbltn',0x84:'pushi',0xd9:'call',0x99:'callv',0xff:'break'}
    types = {0:'d',1:'f',2:'i',3:'l',4:'b',5:'v',6:'s',15:'e'}
    def disassemble(entry, *, whole_root=False):
        name, base, length, offset = entry
        previous = u(base+offset-4) if offset else 0
        if whole_root:
            if offset:
                raise ValueError('whole_root requires a root entry with offset zero')
            end = base + length
        elif previous >> 24 == 0xb6:
            end = base+offset-4+signed(previous & 0x7fffff, 23)*4
        else:
            ends = [base+o for _,b,_,o in entries if b == base and o > offset]
            end = min(ends, default=base+length)
        a = base+offset
        print(f'FUNCTION {name} base={base:#x} offset={offset:#x} end={end-base:#x}')
        while a < end:
            w = u(a); op=w>>24; t=(w>>16)&15; size=4; arg=''
            assert op in ops, (name, hex(a), hex(w))
            if op in (0xb6,0xb7,0xb8,0xba,0xbb):
                delta = signed(w & 0x7fffff, 23)
                arg = f'-> {a-base+delta*4:05x}'
            elif op in (0xc0,0xc1,0xc2,0xc3,0x84):
                if t == 15: arg=str(signed(w&0xffff,16))
                elif t in (0,3):
                    size=12;arg=str(struct.unpack_from('<d' if t==0 else '<q',data,a+4)[0])
                else:
                    size=8
                    if t==6: arg=repr(strings[u(a+4)])
                    elif a in refs: arg=refs[a]
                    elif t==5: arg=f'UNRESOLVED {u(a+4):08x}'
                    else:arg=str(signed(u(a+4),32))
                if t==5:arg=f'[{signed(w&0xffff,16)}] '+arg
            elif op==0x45:
                if t!=15:size=8;arg=f'[{signed(w&0xffff,16)}] '+refs.get(a, f'UNRESOLVED {u(a+4):08x}')
            elif op==0xd9:size=8;arg=f'{refs.get(a,"UNRESOLVED")} argc={w&0xffff}'
            elif op==0xff:
                arg=str(signed(w&0xffff,16))
                if t==2:size=8;arg+=' '+refs.get(a,str(u(a+4)))
            elif op==0x15:arg={1:'<',2:'<=',3:'==',4:'!=',5:'>=',6:'>'}.get((w>>8)&255,'?')
            elif op in (0x86,0x99):arg=str(w&0xffff)
            print(f'{a-base:05x} {ops[op]}.{types.get(t,str(t))} {arg}')
            a+=size
        print()
    return {key: value for key, value in locals().items()
            if key in ('data', 'u', 'signed', 'chunks', 'strings', 'names', 'refs',
                       'entries', 'ops', 'types', 'disassemble')}
