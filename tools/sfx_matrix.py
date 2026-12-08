"""Drive the Zelda 1 sound engine directly (bank 0 + fixed bank) and check, for every
square-channel effect played over every song:
  - fixed build: music writes to $4000-$4007 == original music with NO effect (never muted)
  - fixed build: effect writes on $5000-$5007 == original effect writes on $4000-$4007
usage: sfx_matrix.py ORIG.nes FIXED.nes"""
import sys
from py65.devices.mpu6502 import MPU
from py65.memory import ObservableMemory

LEVEL = 4
SONGS = {'overworld': 0x01, 'dungeon': 0x40, 'intro': 0x80, 'ending': 0x10, 'level9': 0x08, 'triforce': 0x02, 'item': 0x04}
EFFECTS = [('sq1', 0x0604, 1 << i) for i in range(8)] + [('sq2', 0x0602, 1 << i) for i in range(7)]

def load(path):
    rom = open(path, 'rb').read()[16:]
    return rom[0:0x4000], rom[7 * 0x4000:8 * 0x4000]

def run(path, song, eff, frames=150, start=20, beep_repeat=False):
    b0, fx = load(path); m = ObservableMemory()
    for i, b in enumerate(b0): m[0x8000 + i] = b
    for i, b in enumerate(fx): m[0xC000 + i] = b
    m[0x0300] = 0xEA
    log = []; frame = [0]; ctx = [None]
    def w(a, v): log.append((frame[0], a, v & 0xFF, ctx[0]))
    m.subscribe_to_write(list(range(0x4000, 0x4018)) + list(range(0x5000, 0x5016)), w)
    cpu = MPU(memory=m)
    for f in range(frames):
        frame[0] = f
        if f == 0: m[0x0600] = song; m[0x10] = LEVEL
        if eff and f == start: m[eff[1]] = eff[2]
        if eff and beep_repeat and f > start and f % 4 == 0 and eff[2] == 0x40 and eff[1] == 0x0604:
            m[0x0604] = m[0x0604] | 0x40
        cpu.sp = 0xFD; cpu.stPush(0x02); cpu.stPush(0xFF); cpu.pc = 0x9825
        n = 0
        while cpu.pc != 0x0300:
            pc = cpu.pc
            if pc == 0x98CC: ctx[0] = 'sq1'
            elif pc == 0x9AD5: ctx[0] = 'sq2'
            elif pc == 0x99A0: ctx[0] = 'noise'
            elif pc == 0x9B85: ctx[0] = 'dmc'
            elif pc == 0x9C6B: ctx[0] = 'music'
            elif pc in (0x983D, 0x9840, 0x9843, 0x9846, 0x9849, 0xA043, 0xA046): ctx[0] = 'engine'
            cpu.step(); n += 1
            assert n < 200000
    return log

def main():
    orig, fixed = sys.argv[1], sys.argv[2]
    fails = 0; tested = 0; restored = 0
    for sname, song in SONGS.items():
        ref = run(orig, song, None)
        ref_music = [(f, a, v) for f, a, v, c in ref if a < 0x4008 and c == 'music']
        for eff in EFFECTS:
            if eff == ('sq1', 0x0604, 0x80): continue      # "stop music" command, not an effect
            for beep in ((False, True) if eff[2] == 0x40 and eff[0] == 'sq1' else (False,)):
                o = run(orig, song, eff, beep_repeat=beep); x = run(fixed, song, eff, beep_repeat=beep)
                o_eff = [(f, a + 0x1000, v) for f, a, v, c in o if c == eff[0] and a < 0x4008]
                if not o_eff: continue
                tested += 1
                x_eff = [(f, a, v) for f, a, v, c in x if c == eff[0]]
                x_music = [(f, a, v) for f, a, v, c in x if a < 0x4008 and c == 'music']
                leak = [w for w in x if w[3] in ('sq1', 'sq2') and w[1] < 0x4008]
                music_ok = x_music == ref_music
                sfx_ok = x_eff == o_eff and not leak
                lo = 0x4000 if eff[0] == 'sq1' else 0x4004
                restored += len({f for f, a, v in ref_music if lo <= a < lo + 4} - {f for f, a, v, c in o if c == 'music' and lo <= a < lo + 4})
                if not (music_ok and sfx_ok):
                    fails += 1
                    print(f'FAIL {sname:9s} {eff[0]} bit {eff[2]:02x}{" beep-repeat" if beep else ""}: music_ok={music_ok} sfx_ok={sfx_ok} leak={len(leak)}')
                    if not sfx_ok:
                        for i,(p,q) in enumerate(zip(o_eff, x_eff)):
                            if p != q: print('   first diff', i, p, q); break
                        else: print('   lengths', len(o_eff), len(x_eff))
    print(f'{tested} effect/song combinations tested, {fails} failures; '
          f'{restored} square music frames that the original muted now play')
main()
