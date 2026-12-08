"""Tiny two-pass 6502 assembler for small patches.
Lines: 'label:' , 'OP', 'OP #$xx', 'OP $xxxx', 'OP $xx', 'OP $xxxx,X', 'OP $xxxx,Y', 'OP label', 'OP label,Y',
'.byte a,b,..', 'OP #<label' / '#>label'. Labels may be given externally (dict)."""
import re
OPS = {
 ('LDA','imm'):0xA9,('LDA','zp'):0xA5,('LDA','abs'):0xAD,('LDA','absx'):0xBD,('LDA','absy'):0xB9,('LDA','indy'):0xB1,
 ('LDX','imm'):0xA2,('LDX','abs'):0xAE,('LDY','imm'):0xA0,('LDY','abs'):0xAC,
 ('STA','zp'):0x85,('STA','abs'):0x8D,('STA','absx'):0x9D,('STA','absy'):0x99,('STX','abs'):0x8E,('STY','abs'):0x8C,
 ('CMP','imm'):0xC9,('CMP','abs'):0xCD,('CPX','imm'):0xE0,('CPY','imm'):0xC0,
 ('AND','imm'):0x29,('AND','abs'):0x2D,('ADC','zp'):0x65,('LDY','zp'):0xA4,('STY','zp'):0x84,('LDX','absy'):0xBE,('LDA','absx'):0xBD,('ORA','imm'):0x09,('ORA','absy'):0x19,('ORA','absx'):0x1D,('ORA','abs'):0x0D,('ORA','zp'):0x05,('EOR','imm'):0x49,('ADC','imm'):0x69,('SBC','imm'):0xE9,
 ('BEQ','rel'):0xF0,('BNE','rel'):0xD0,('BCC','rel'):0x90,('BCS','rel'):0xB0,('BMI','rel'):0x30,('BPL','rel'):0x10,
 ('JSR','abs'):0x20,('JMP','abs'):0x4C,('RTS',None):0x60,('PHA',None):0x48,('PLA',None):0x68,('TAX',None):0xAA,
 ('TAY',None):0xA8,('TXA',None):0x8A,('TYA',None):0x98,('INX',None):0xE8,('INY',None):0xC8,('DEX',None):0xCA,
 ('DEY',None):0x88,('CLC',None):0x18,('SEC',None):0x38,('LSR',None):0x4A,('ASL',None):0x0A,('NOP',None):0xEA,
 ('PHP',None):0x08,('TSX',None):0xBA,('ASL','abs'):0x0E,('ROL','abs'):0x2E,('LSR','abs'):0x4E,('ROR','abs'):0x6E,('ROL',None):0x2A,('ROR',None):0x6A,('ADC','abs'):0x6D,('SBC','abs'):0xED,('ADC','absx'):0x7D,('CPX','abs'):0xEC,('CPY','abs'):0xCC,('BIT','abs'):0x2C,('LDY','absx'):0xBC,('STX','zp'):0x86,('LDX','zp'):0xA6,('LDA','zp'):0xA5,('EOR','abs'):0x4D,('BVC','rel'):0x50,('BVS','rel'):0x70,('ORA','imm'):0x09,('AND','absx'):0x3D,('CMP','absx'):0xDD,('PLP',None):0x28,('DEC','abs'):0xCE,('INC','abs'):0xEE,
}
SIZE = {None:1,'imm':2,'zp':2,'abs':3,'absx':3,'absy':3,'indy':2,'rel':2}
def num(s, labels):
    s = s.strip()
    if s.startswith('<'): return num(s[1:], labels) & 0xFF
    if s.startswith('>'): return num(s[1:], labels) >> 8
    m = re.match(r'^([A-Za-z_]\w*)([+-]\d+)?$', s)
    if m: return labels[m.group(1)] + int(m.group(2) or 0)
    if s.startswith('$'): return int(s[1:], 16)
    return int(s)
INV = {'BEQ':'BNE','BNE':'BEQ','BCC':'BCS','BCS':'BCC','BMI':'BPL','BPL':'BMI','BVC':'BVS','BVS':'BVC'}
def assemble(src, org, labels=None):
    longs = set()
    while True:
        try:
            return _assemble(src, org, labels, longs)
        except LongBranch as e:
            longs.add(e.args[0])
class LongBranch(Exception): pass
def _assemble(src, org, labels, longs):
    labels = dict(labels or {})
    for pas in (1, 2, 3):
        pc = org; out = bytearray()
        for li, raw in enumerate(src.split('\n')):
            line = raw.split(';')[0].strip()
            if not line: continue
            if line.endswith(':'): labels[line[:-1]] = pc; continue
            if line.startswith('.byte'):
                vals = [num(v, labels) if pas >= 2 else 0 for v in line[5:].split(',')]
                out += bytes(v & 0xFF for v in vals); pc += len(vals); continue
            parts = line.split(None, 1); op = parts[0].upper(); arg = parts[1].strip() if len(parts) > 1 else None
            if arg is None: mode = None
            elif arg.startswith('#'): mode = 'imm'
            elif op in ('BEQ','BNE','BCC','BCS','BMI','BPL','BVC','BVS'): mode = 'rel'
            elif arg.startswith('(') and arg.endswith('),Y'): mode = 'indy'
            elif arg.upper().endswith(',X'): mode = 'absx'
            elif arg.upper().endswith(',Y'): mode = 'absy'
            else:
                mode = 'abs'
                if pas >= 2 and (op, 'zp') in OPS and num(arg, labels) < 0x100 and arg.startswith('$') and len(arg) <= 3: mode = 'zp'
                elif pas == 1 and arg.startswith('$') and len(arg) <= 3 and (op, 'zp') in OPS: mode = 'zp'
            n = SIZE[mode]
            if mode == 'rel' and li in longs:
                if pas >= 2:
                    out += bytes([OPS[(INV[op], 'rel')], 3, 0x4C]); t = num(arg, labels); out += bytes([t & 0xFF, t >> 8])
                pc += 5; continue
            if pas >= 2:
                code = OPS[(op, mode)]; out.append(code)
                if mode == 'rel':
                    t = num(arg, labels); off = t - (pc + 2)
                    if not -128 <= off <= 127: raise LongBranch(li)
                    out.append(off & 0xFF)
                elif mode in ('imm',): out.append(num(arg[1:], labels) & 0xFF)
                elif mode in ('zp',): out.append(num(arg, labels) & 0xFF)
                elif mode == 'indy': out.append(num(arg[1:-3], labels) & 0xFF)
                elif mode in ('abs','absx','absy'):
                    v = num(re.sub(r',[XYxy]$', '', arg), labels); out += bytes([v & 0xFF, v >> 8])
            pc += n
    return bytes(out), labels
