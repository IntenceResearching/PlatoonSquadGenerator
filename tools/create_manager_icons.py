"""Reproducible, original 32px UI glyphs; ARGB8888 DDS, no dependencies."""
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'mods/current/PlatoonSquadGenerator/textures'


def icon(kind):
    pixels=[(0,0,0,0)]*1024
    def rect(x1,y1,x2,y2,c):
        for y in range(y1,y2):
            for x in range(x1,x2):
                pixels[y*32+x]=c
    def circle(cx,cy,r,c):
        for y in range(32):
            for x in range(32):
                if (x-cx)**2+(y-cy)**2<=r*r:pixels[y*32+x]=c
    if kind=='save-disk':
        rect(2,2,30,30,(34,116,205,255)); rect(6,3,25,14,(210,224,232,255))
        rect(19,4,23,12,(49,66,88,255)); rect(7,18,25,29,(234,244,249,255))
        rect(10,21,23,23,(92,140,176,255)); rect(10,25,23,27,(92,140,176,255))
    elif kind in ('repeat-minus','repeat-plus','cycle-list'):
        # Compact repeat ring with a distinct plus or minus glyph.
        for y in range(32):
            for x in range(32):
                d=(x-15)**2+(y-15)**2
                if 100<=d<=169 and not (x>22 and y<12): pixels[y*32+x]=(205,225,235,255)
        rect(21,3,29,6,(205,225,235,255)); rect(26,3,29,12,(205,225,235,255))
        if kind!='cycle-list': rect(10,14,21,17,(255,255,255,255))
        if kind=='repeat-plus': rect(14,10,17,21,(255,255,255,255))
    else:
        circle(16,16,15,(167,36,48,255)); circle(16,12,10,(247,235,219,255))
        rect(9,17,24,25,(247,235,219,255)); rect(10,10,14,15,(49,27,33,255))
        rect(19,10,23,15,(49,27,33,255)); rect(15,16,18,19,(49,27,33,255))
        for x in (12,16,20):rect(x,22,x+1,25,(94,59,62,255))
    header=[124,0x100F,32,32,128,0,0]+[0]*11+[32,0x41,0,32,0xff0000,0xff00,0xff,0xff000000]+[0x1000,0,0,0,0]
    return b'DDS '+struct.pack('<31I',*header)+b''.join(bytes((b,g,r,a)) for r,g,b,a in pixels)


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    for kind in ('save-disk','delete-skull','repeat-minus','repeat-plus','cycle-list'):
        (DEST/f'{kind}.dds').write_bytes(icon(kind))


if __name__=='__main__':main()
