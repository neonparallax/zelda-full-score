"""Zelda 1 sound fix: square-channel SFX -> MMC5 squares, music never muted.
Applies to an MMC5-converted ROM (vanilla or Redux; bank 0 sound engine is identical).
usage: build_sound.py IN_MMC5.nes OUT.nes"""
import sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
from asm6502 import assemble

FREE = 0xA000          # bank 0 free space (vanilla and Redux)
SFX2_LO = '$5C01'      # MMC5 ExRAM: SFX square-2 timer low (pitch bend base)
NEW = f"""
sfx1_freq:
TAY
LDA $9F01,Y
BEQ f1done
STA $5002
LDA $9F00,Y
ORA #$08
STA $5003
f1done:
RTS
sfx2_freq:
TAY
LDA $9F01,Y
BEQ f2done
STA {SFX2_LO}
STA $5006
LDA $9F00,Y
ORA #$08
STA $5007
f2done:
RTS
bend2:
LDX {SFX2_LO}
JMP $9C54
silence_all:
LDA #$00
STA $4015
STA $5015
LDA #$03
STA $5015
LDA #$0F
STA $4015
RTS
sq1_and_guard:
JSR $98CC
LDA $0605
BNE g1
LDA #$30
STA $5000
g1:
LDA $0607
BNE g2
LDA #$30
STA $5004
g2:
RTS
"""
def patch(rom):
    rom = bytearray(rom); H = 16
    assert rom[6] >> 4 == 5, 'apply to the MMC5-converted ROM'
    def at(addr): return H + addr - 0x8000      # bank 0
    def setb(addr, old, new):
        o = at(addr); assert rom[o:o+len(old)] == bytes(old), (hex(addr), rom[o:o+len(old)].hex(), bytes(old).hex())
        rom[o:o+len(new)] = bytes(new)
    code, L = assemble(NEW, FREE)
    o = at(FREE); assert all(b == 0xFF for b in rom[o:o+len(code)]), 'free space not free'
    rom[o:o+len(code)] = code
    lo = lambda n: L[n] & 0xFF; hi = lambda n: L[n] >> 8
    # --- square 1 SFX ($0604 handler) -> MMC5 square 1 ---
    setb(0x9900, [0x8E,0x00,0x40], [0x8E,0x00,0x50])
    setb(0x9905, [0x8E,0x03,0x40], [0x8E,0x03,0x50])
    setb(0x990A, [0x8E,0x02,0x40], [0x8E,0x02,0x50])
    setb(0x9911, [0x8D,0x00,0x40], [0x8D,0x00,0x50])
    setb(0x991D, [0x20,0x0D,0x9C], [0x20,lo('sfx1_freq'),hi('sfx1_freq')])
    setb(0x9922, [0x8D,0x01,0x40], [0x8D,0x01,0x50])
    # --- square 2 SFX ($0602 handler) -> MMC5 square 2 ---
    setb(0x9B14, [0x8E,0x04,0x40], [0x8E,0x04,0x50])
    setb(0x9B19, [0x8E,0x07,0x40], [0x8E,0x07,0x50])
    setb(0x9B21, [0x8E,0x06,0x40], [0x8E,0x06,0x50])
    setb(0x9B32, [0x20,0x2B,0x9C], [0x20,lo('sfx2_freq'),hi('sfx2_freq')])
    setb(0x9B37, [0x8D,0x05,0x40], [0x8D,0x05,0x50])
    setb(0x9B3C, [0x8D,0x04,0x40], [0x8D,0x04,0x50])
    setb(0x9B57, [0x8D,0x04,0x40], [0x8D,0x04,0x50])
    setb(0x9B5C, [0xA6,0x6B,0x20,0x54,0x9C], [0x20,lo('bend2'),hi('bend2'),0xEA,0xEA])
    setb(0x9B61, [0x8E,0x06,0x40], [0x8E,0x06,0x50])
    # --- music: never skip square 1/2 because an effect is playing ---
    setb(0x9D65, [0xAE,0x07,0x06], [0xA2,0x00,0xEA])
    setb(0x9D83, [0xAC,0x07,0x06], [0xA0,0x00,0xEA])
    setb(0x9DD0, [0xAE,0x05,0x06], [0xA2,0x00,0xEA])
    setb(0x9DEE, [0xAE,0x05,0x06], [0xA2,0x00,0xEA])
    # --- pause and music-stop silence MMC5 squares too ---
    setb(0x9829, [0xA9,0x00,0x8D,0x15,0x40,0xA9,0x0F,0x8D,0x15,0x40],
                 [0x20,lo('silence_all'),hi('silence_all')] + [0xEA]*7)
    setb(0x9D4B, [0x8D,0x15,0x40,0xA9,0x0F,0x8D,0x15,0x40,0x60],
                 [0x20,lo('silence_all'),hi('silence_all'),0x60] + [0xEA]*5)
    # --- after the SFX handlers: silence an MMC5 square whose effect was cancelled ---
    setb(0x9846, [0x20,0xCC,0x98], [0x20,lo('sq1_and_guard'),hi('sq1_and_guard')])
    return bytes(rom), L, len(code)

if __name__ == '__main__':
    out, L, n = patch(open(sys.argv[1], 'rb').read())
    open(sys.argv[2], 'wb').write(out); print('wrote', sys.argv[2], 'new code', n, 'bytes', {k: hex(v) for k, v in L.items() if not k.startswith(('f1','f2','g'))})
