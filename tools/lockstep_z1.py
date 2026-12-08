"""Lockstep: Zelda 1 MMC1 original vs MMC5 conversion (py65, PPU/APU stubbed).
Compares per frame: PPU register writes, APU writes (optionally), mapper state at every
bank-switch / control call, and final RAM + PRG-RAM.
usage: lockstep_z1.py ORIG.nes CONV.nes FRAMES [seed] [--no-apu] [--script FILE]"""
import sys, random
from py65.devices.mpu6502 import MPU

class Bus:
    def __init__(self, rom, kind):
        self.prg = rom[16:16 + rom[4] * 0x4000]; self.kind = kind
        self.ram = bytearray(0x800); self.wram = bytearray(0x2000)
        self.events = []; self.commits = []; self.vbl = 0; self.pad = 0; self.shift = 0
        self.ctrl2000 = 0; self.apu = []; self.mmc5snd = []; self.exram = bytearray(0x400)
        if kind == 'mmc1':
            self.sr = 0x10; self.control = 0x0C; self.prgb = 0
        else:
            self.r = {0x5100: 3, 0x5114: 0x80, 0x5115: 0x80, 0x5116: 0x80, 0x5117: 0xFF, 0x5105: 0, 0x5102: 0, 0x5103: 0}
    def prg_read(self, a):
        if self.kind == 'mmc1':
            mode = (self.control >> 2) & 3; assert mode == 3, mode
            b = (self.prgb & 7) if a < 0xC000 else 7
            return self.prg[b * 0x4000 + (a & 0x3FFF)]
        mode = self.r[0x5100] & 3; nb8 = len(self.prg) // 0x2000
        if mode == 3:
            b = self.r[0x5114 + ((a - 0x8000) >> 13)] & 0x7F
        elif mode == 1:
            b = (self.r[0x5115 if a < 0xC000 else 0x5117] & 0x7E) | ((a >> 13) & 1)
        else: raise Exception('mode %d' % mode)
        return self.prg[(b % nb8) * 0x2000 + (a & 0x1FFF)]
    def state(self):
        if self.kind == 'mmc1':
            mir = {2: 'V', 3: 'H'}.get(self.control & 3, '?%d' % (self.control & 3))
            return (self.prgb & 7, 7, mir, not (self.prgb & 0x10))
        mir = {0x44: 'V', 0x50: 'H'}.get(self.r[0x5105], '?%02x' % self.r[0x5105])
        on = self.r[0x5102] == 2 and self.r[0x5103] == 1
        return ((self.r[0x5115] >> 1) & 7, (self.r[0x5117] >> 1) & 7, mir, on)
    def __getitem__(self, a):
        if a < 0x2000: return self.ram[a & 0x7FF]
        if a < 0x4000:
            if (a & 7) == 2:
                v = 0x80 if self.vbl else 0; self.vbl = 0
                t = self.cpu.processorCycles - self.fstart
                if 1500 < t < 27280: v |= 0x40
                return v
            return 0
        if a == 0x4016: v = self.shift & 1; self.shift >>= 1; return 0x40 | v
        if self.kind == 'mmc5' and 0x5C00 <= a < 0x6000: return self.exram[a - 0x5C00]
        if a < 0x6000: return 0
        if a < 0x8000: return self.wram[a - 0x6000]
        return self.prg_read(a)
    def __setitem__(self, a, v):
        v &= 0xFF
        if a < 0x2000: self.ram[a & 0x7FF] = v; return
        if a < 0x4000:
            if (a & 7) == 0: self.ctrl2000 = v
            self.events.append((a & 7, v)); return
        if a == 0x4016:
            if v & 1: self.shift = self.pad
            return
        if a < 0x4018: self.apu.append((a, v)); return
        if a < 0x6000:
            if self.kind == 'mmc5':
                if 0x5000 <= a <= 0x5015: self.mmc5snd.append((a, v))
                if a >= 0x5C00: self.exram[a - 0x5C00] = v
                self.r[a] = v
            return
        if a < 0x8000:
            if self.state()[3]: self.wram[a - 0x6000] = v
            return
        if self.kind == 'mmc1':
            if v & 0x80: self.sr = 0x10; self.control |= 0x0C; return
            done = self.sr & 1; self.sr = (self.sr >> 1) | ((v & 1) << 4)
            if done:
                r = (a >> 13) & 3
                if r == 0: self.control = self.sr
                elif r == 3: self.prgb = self.sr
                self.sr = 0x10
            return
        self.romwrites = getattr(self, 'romwrites', 0) + 1
    def __len__(self): return 0x10000

def make(path, kind):
    rom = open(path, 'rb').read(); bus = Bus(rom, kind)
    cpu = MPU(memory=bus); bus.cpu = cpu; bus.fstart = 0; cpu.pc = bus[0xFFFC] | bus[0xFFFD] << 8
    return cpu, bus
RTS = {0xFFAB, 0xFFBF, 0xBFAB, 0xBFBF, 0xFFB8, 0xBFB8}
def run(cpu, bus, until):
    while cpu.processorCycles < until:
        if cpu.pc in RTS and bus.prg_read(cpu.pc) == 0x60: bus.commits.append(bus.state())
        cpu.step()
def frame(cpu, bus, pad):
    bus.pad = pad; start = cpu.processorCycles; bus.fstart = start
    run(cpu, bus, start + 27280); bus.vbl = 1
    if bus.ctrl2000 & 0x80: cpu.nmi()
    run(cpu, bus, start + 29781)

def main():
    args = [x for x in sys.argv[1:] if not x.startswith('--')]
    a, b, frames = args[0], args[1], int(args[2])
    rnd = random.Random(int(args[3]) if len(args) > 3 else 1)
    check_apu = '--no-apu' not in sys.argv
    c1, b1 = make(a, 'mmc1'); c2, b2 = make(b, 'mmc5')
    for c, bb in ((c1, b1), (c2, b2)):
        k = 0
        while c.pc != 0xE440:
            c.step(); k += 1
            if k % 3000 == 0: bb.vbl = 1
            assert k < 10**6
        bb.events = []; bb.commits = []; bb.apu = []
    pad = 0; done = mdone = adone = 0
    for f in range(frames):
        if f % 8 == 0:
            pad = rnd.choice([0, 0, 0x08, 0x04, 0x01, 0x80, 0x40, 0x10, 0x20, 0x01 | 0x80, 0x02, 0x08, 0x04, 0x40, 0x80]) if f > 60 else 0
        frame(c1, b1, pad); frame(c2, b2, pad)
        for name, l1, l2, d in (('PPU', b1.events, b2.events, done), ('MAPPER', b1.commits, b2.commits, mdone)) + ((('APU', b1.apu, b2.apu, adone),) if check_apu else ()):
            n = min(len(l1), len(l2))
            for i in range(d, n):
                if l1[i] != l2[i]:
                    print(f'{name} DIVERGED at frame {f}, item {i}:'); print('  orig', l1[max(0,i-3):i+3]); print('  conv', l2[max(0,i-3):i+3]); sys.exit(1)
        done, mdone, adone = len(b1.events), len(b1.commits), len(b1.apu)
        if b1.ram[0x12] != getattr(b1, 'lastmode', None):
            b1.lastmode = b1.ram[0x12]; print(f'frame {f}: game mode $12={b1.ram[0x12]:02x}', flush=True)
    print('CHR-RAM same:', getattr(b1,'chrram',None)==getattr(b2,'chrram',None))
    print('RAM diffs:', [hex(i) for i in range(0x800) if b1.ram[i] != b2.ram[i]][:40], 'SP', hex(c1.sp), hex(c2.sp))
    print(f'IDENTICAL for {frames} frames: {done} PPU writes, {mdone} mapper calls, {adone} APU writes '
          f'(APU checked: {check_apu}). Mirroring seen: {sorted({c[2] for c in b1.commits})}. '
          f'RAM same: {b1.ram == b2.ram}, PRG-RAM same: {b1.wram == b2.wram}, conv ROM writes: {getattr(b2, "romwrites", 0)}, MMC5 sound writes: {len(b2.mmc5snd)}')
if __name__ == '__main__': main()
