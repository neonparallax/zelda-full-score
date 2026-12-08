"""Lockstep for Zelda 1 Redux: MMC1 (4 KB CHR animation) vs MMC5 build.
Adds CHR-bank tracking: MMC1 CHR0/CHR1 (4 KB mode) vs MMC5 $5123/$5127/$512B and the
'last written set' that MMC5 uses for $2007 access. A MAP event is inserted into the
PPU event stream whenever the effective CHR mapping changes.
usage: lockstep_redux.py ORIG.nes MMC5.nes FRAMES [seed] [--no-apu]"""
import sys, random
import lockstep_z1 as L

class RBus(L.Bus):
    def __init__(self, rom, kind):
        super().__init__(rom, kind); self.chr0 = 0; self.chr1 = 0; self.lastset = 'A'; self.lastmap = None
        self.chrram = bytearray(0x8000); self.v = 0; self.w = 0; self.buf = 0; self.vram = bytearray(0x4000)
    def chr_cpu_bank(self, addr):
        half = addr >> 12
        if self.kind == 'mmc1':
            if self.control & 0x10: return (self.chr0 if half == 0 else self.chr1) & 7
            return ((self.chr0 & 6) + half) & 7
        r = self.r
        if self.lastset == 'B': return r.get(0x512B, 0) & 7
        return r.get(0x5123 if half == 0 else 0x5127, 0) & 7
    def ppu_rw(self, write, val=0):
        a = self.v & 0x3FFF
        if a < 0x2000:
            o = self.chr_cpu_bank(a) * 0x1000 + (a & 0xFFF)
            if write: self.chrram[o] = val; r = None
            else: r = self.buf; self.buf = self.chrram[o]
        else:
            if write: self.vram[a] = val; r = None
            else: r = self.buf; self.buf = self.vram[a]
        self.v = (self.v + (32 if self.ctrl2000 & 4 else 1)) & 0x7FFF
        return r
    def chrmap(self):
        if self.kind == 'mmc1':
            if self.control & 0x10: return (self.chr0 & 7, self.chr1 & 7)
            return ((self.chr0 & 6), (self.chr0 & 6) + 1)
        r = self.r
        if r.get(0x5101, 3) != 1: return ('mode', r.get(0x5101))
        a = (r.get(0x5123, 0) & 7, r.get(0x5127, 0) & 7)
        if r.get(0x512B, 0) & 7 != a[1]: return ('BG mismatch', a, r.get(0x512B))
        if self.lastset != 'A': return ('cpu uses set B', a)
        return a
    def note(self):
        m = (self.chrmap(), self.state()[2])
        if m != self.lastmap: self.events.append(('MAP',) + m); self.lastmap = m
    def __setitem__(self, a, v):
        if self.kind == 'mmc1' and a >= 0x8000:
            v &= 0xFF
            if v & 0x80: self.sr = 0x10; self.control |= 0x0C; return
            done = self.sr & 1; self.sr = (self.sr >> 1) | ((v & 1) << 4)
            if done:
                r = (a >> 13) & 3
                if r == 0: self.control = self.sr
                elif r == 1: self.chr0 = self.sr
                elif r == 2: self.chr1 = self.sr
                else: self.prgb = self.sr
                self.sr = 0x10
            return
        if self.kind == 'mmc5' and 0x5120 <= a <= 0x512B:
            self.lastset = 'A' if a <= 0x5127 else 'B'
        if 0x2000 <= a < 0x4000:
            self.note(); r = a & 7
            if r == 2 or False: pass
            if r == 6:
                if self.w == 0: self.v = (self.v & 0xFF) | ((v & 0x3F) << 8); self.w = 1
                else: self.v = (self.v & 0xFF00) | (v & 0xFF); self.w = 0
            elif r == 7: self.ppu_rw(True, v & 0xFF)
            elif r == 5: self.w ^= 1
        super().__setitem__(a, v)
    def __getitem__(self, a):
        if 0x2000 <= a < 0x4000:
            r = a & 7
            if r == 7: return self.ppu_rw(False)
            if r == 2: self.w = 0
        return super().__getitem__(a)

L.Bus = RBus
def frame(cpu, bus, pad):
    bus.pad = pad; start = cpu.processorCycles; bus.fstart = start
    L.run(cpu, bus, start + 27280); bus.vbl = 1; bus.note()
    if bus.ctrl2000 & 0x80: cpu.nmi()
    L.run(cpu, bus, start + 29781)
L.frame = frame
_orig_main = L.main
if __name__ == '__main__':
    import atexit
    L.main()
