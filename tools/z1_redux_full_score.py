"""Zelda 1 Redux (3.3.3, any optional patches) -> MMC5 + Full Score sound fix.
usage: build_redux.py IN_REDUX.nes OUT.nes [--no-sound]"""
import sys
sys.path.insert(0, __import__("os").path.dirname(__file__)); sys.path.insert(0, '.')
from asm6502 import assemble
from z1_mmc5_convert import PRGSW, CTRL
import z1_sound_fix as build_sound

INIT0_ADDR = 0xA100   # bank 0, after the sound-fix code
INIT0 = """
LDA #$00
LDX #$01
LDY #$02
STX $5101
STY $5102
STX $5103
STY $5104
STA $5113
STA $5123
STA $512B
STA $5127
STA $5130
STA $5204
LDA #$50
STA $5105
LDA #$03
STA $5015
RTS
"""
RESET = f"""
.byte $78,$D8
LDA #$00
STA $2000
LDX #$02
w:
BIT $2002
BPL w
DEX
BNE w
LDX #$FF
.byte $9A
LDA #$01
STA $5100
LDA #$00
JSR $FFAC
JSR ${INIT0_ADDR:04X}
LDA #$03
JSR $FFAC
JSR $ADE8
JMP $E440
"""
CHR1 = """
STA $512B
STA $5127
LSR
LSR
LSR
LSR
RTS
"""
CHR1_INLINE = CHR1.replace("RTS\n", "") + "NOP\n" * 9
CHR0_INLINE = "STA $5123\n" + "NOP\n" * 12

MMC1_SERIAL = lambda reg: bytes([0x8D, 0x00, reg] + [0x4A, 0x8D, 0x00, reg] * 4)   # STA/LSR x5 (19 bytes)
REGIONS = []   # (file offset, length) of every region this patch rewrites

def convert(rom, sound=True):
    rom = bytearray(rom); H = 16
    def off(bank, addr): return H + bank * 0x4000 + addr - (0xC000 if bank == 7 else 0x8000)
    def put(bank, addr, src, length, expect=None):
        code = assemble(src, addr)[0] if isinstance(src, str) else bytes(src)
        assert len(code) <= length, (hex(addr), len(code), length)
        o = off(bank, addr)
        if expect is not None: assert bytes(rom[o:o + len(expect)]) == expect, (bank, hex(addr), rom[o:o+len(expect)].hex())
        rom[o:o + length] = code + b'\xFF' * (length - len(code)) if not (isinstance(src, str) and 'NOP' in src) else code + b'\xEA' * (length - len(code))
        REGIONS.append((o, length))
    REGIONS.clear()
    for bank in range(8):
        hi = 0xF000 if bank == 7 else 0xB000
        put(bank, hi + 0xF98, CTRL, 20, expect=MMC1_SERIAL(0x80) + b'\x60')
        put(bank, hi + 0xFAC, PRGSW, 20, expect=MMC1_SERIAL(0xE0) + b'\x60')
    put(7, 0xFF50, RESET, 45, expect=bytes.fromhex('78d8a9008d0020a2ff9a'))
    put(7, 0xFF7D, CHR1, 20, expect=MMC1_SERIAL(0xC0) + b'\x60')
    put(5, 0xBFDB, CHR1, 20, expect=MMC1_SERIAL(0xC0) + b'\x60')
    put(6, 0x9DA0, CHR1, 20, expect=MMC1_SERIAL(0xC0) + b'\x60')
    put(3, 0xAC0D, CHR1_INLINE, 19, expect=MMC1_SERIAL(0xC0))
    put(3, 0xAC3F, CHR1_INLINE, 19, expect=MMC1_SERIAL(0xC0))
    put(3, 0xAE25, CHR0_INLINE, 15, expect=bytes([0x8D, 0x00, 0xA0] * 5))
    c = assemble(INIT0, INIT0_ADDR)[0]; o = off(0, INIT0_ADDR)
    assert all(b == 0xFF for b in rom[o:o + len(c)]); rom[o:o + len(c)] = c; REGIONS.append((o, len(c)))
    # NES 2.0: mapper 5, battery, 8 KB PRG-NVRAM, 32 KB CHR-RAM (Redux's animation banks)
    rom[0:16] = bytes([0x4E,0x45,0x53,0x1A, 0x08, 0x00, 0x52, 0x08, 0x00, 0x00, 0x70, 0x09, 0,0,0,0]); REGIONS.append((0, 16))
    if sound:
        before = bytes(rom)
        rom, L, n = build_sound.patch(bytes(rom)); rom = bytearray(rom)
        assert INIT0_ADDR >= 0xA000 + n
        i = 0
        while i < len(rom):
            if rom[i] != before[i]:
                j = i
                while j < len(rom) and rom[j] != before[j]: j += 1
                REGIONS.append((i, j - i)); i = j
            else: i += 1
    return bytes(rom)

if __name__ == '__main__':
    out = convert(open(sys.argv[1], 'rb').read(), sound='--no-sound' not in sys.argv)
    open(sys.argv[2], 'wb').write(out); print('wrote', sys.argv[2], 'regions', len(REGIONS))
