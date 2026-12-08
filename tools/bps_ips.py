import sys, zlib
def apply(src, patch):
    assert patch[:4]==b'BPS1'
    p=4
    def num():
        nonlocal p; d=0; s=1
        while True:
            x=patch[p]; p+=1; d+=(x&0x7f)*s
            if x&0x80: break
            s<<=7; d+=s
        return d
    ss=num(); ts=num(); ms=num(); p+=ms
    out=bytearray(ts); o=0; sr=0; tr=0
    end=len(patch)-12
    while p<end:
        d=num(); cmd=d&3; ln=(d>>2)+1
        if cmd==0: out[o:o+ln]=src[o:o+ln]; o+=ln
        elif cmd==1: out[o:o+ln]=patch[p:p+ln]; p+=ln; o+=ln
        else:
            d=num(); off=(-1 if d&1 else 1)*(d>>1)
            if cmd==2:
                sr+=off
                for i in range(ln): out[o]=src[sr]; o+=1; sr+=1
            else:
                tr+=off
                for i in range(ln): out[o]=out[tr]; o+=1; tr+=1
    assert zlib.crc32(out)==int.from_bytes(patch[-8:-4],'little'), "crc"
    return bytes(out)
def ips(rom, patch):
    rom=bytearray(rom); p=5
    while patch[p:p+3]!=b'EOF':
        off=int.from_bytes(patch[p:p+3],'big'); n=int.from_bytes(patch[p+3:p+5],'big'); p+=5
        if n==0:
            rl=int.from_bytes(patch[p:p+2],'big'); v=patch[p+2]; p+=3
            if off+rl>len(rom): rom+=bytes(off+rl-len(rom))
            rom[off:off+rl]=bytes([v])*rl
        else:
            if off+n>len(rom): rom+=bytes(off+n-len(rom))
            rom[off:off+n]=patch[p:p+n]; p+=n
    return bytes(rom)
