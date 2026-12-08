"""Zelda 1 MMC1 -> MMC5 mapper conversion (no sound changes yet).
usage: build_conv.py IN.nes OUT.nes   (IN = PRG0 with any iNES/NES2.0 header)"""
import sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
from asm6502 import assemble

# PRG bank switch (A = 16K bank). Same exit state as the MMC1 routine: A = A>>4, X/Y kept.
PRGSW = """
PHA
ASL
ORA #$80
STA $5115
PLA
LSR
LSR
LSR
LSR
RTS
"""
# MMC1 control write (A = $0E vertical / $0F horizontal). Only mirroring matters here.
CTRL = """
PHA
AND #$01
BEQ vert
LDA #$50
BNE setm
vert:
LDA #$44
setm:
STA $5105
PLA
LSR
LSR
LSR
LSR
RTS
"""
RESET1 = """
.byte $78,$D8
LDA #$00
STA $2000
LDX #$FF
.byte $9A
w1:
LDA $2002
AND #$80
BEQ w1
w2:
LDA $2002
AND #$80
BEQ w2
LDA #$FF
STA $5117
LDA #$01
STA $5100
LDA #$02
STA $5102
LDA #$01
STA $5103
LDA #$02
STA $5104
JMP $FFC0
"""
RESET2 = """
LDA #$00
STA $5101
STA $5113
STA $5127
STA $512B
STA $5130
STA $5204
STA $5010
LDA #$50
STA $5105
LDA #$03
STA $5015
LDA #$07
JSR $FFAC
JMP $E440
"""
def put(prg, bank, addr, code, limit):
    base = 0xC000 if bank == 7 else 0x8000
    assert addr + len(code) <= limit, (hex(addr), len(code), hex(limit))
    o = bank * 0x4000 + addr - base
    prg[o:o + len(code)] = code
    prg[o + len(code):o + limit - addr] = b'\xFF' * (limit - addr - len(code))

def convert(rom):
    hdr_len = 16
    prg = bytearray(rom[hdr_len:hdr_len + 0x20000]); assert len(prg) == 0x20000
    for bank in range(8):
        hi = 0xF000 if bank == 7 else 0xB000
        c, _ = assemble(CTRL, hi + 0xF98); put(prg, bank, hi + 0xF98, c, hi + 0xFAC)
        c, _ = assemble(PRGSW, hi + 0xFAC); put(prg, bank, hi + 0xFAC, c, hi + 0xFC0)
    c, _ = assemble(RESET1, 0xFF50); put(prg, 7, 0xFF50, c, 0xFF98)
    c, _ = assemble(RESET2, 0xFFC0); put(prg, 7, 0xFFC0, c, 0xFFEA)
    # NES 2.0: mapper 5, battery, 8 KB PRG-NVRAM, 8 KB CHR-RAM
    hdr = bytes([0x4E,0x45,0x53,0x1A, 0x08, 0x00, 0x52, 0x08, 0x00, 0x00, 0x70, 0x07, 0,0,0,0])
    return hdr + bytes(prg) + rom[hdr_len + 0x20000:]

if __name__ == '__main__':
    out = convert(open(sys.argv[1], 'rb').read())
    open(sys.argv[2], 'wb').write(out); print('wrote', sys.argv[2], len(out))
