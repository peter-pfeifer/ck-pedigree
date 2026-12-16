#!/usr/bin/env python3
"""Overenie čítania (napr. po pomocníkovi): výrez zápisu rozdelený na dve polovice 1900 px.
Použitie: overit.py <snímka.jpg> x0,y0,x1,y1 <prefix> [v] [--kontrast]  (v = deliť vodorovne; --kontrast = vyblednutý zápis)
"""
import os,sys,subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I nepridá priečinok nástroja
import obrazky   # ImageMagick, alebo Pillow keď ImageMagick nie je
if len([a for a in sys.argv[1:] if a != "--kontrast"]) < 3 or sys.argv[1] in ("-h", "--help"):   # nápověda místo pádu
    sys.exit(__doc__.strip())
for _s in (sys.stdout, sys.stderr):   # UTF-8 výstup i na Windows bez -X utf8 (cp1250 neumí třeba „→“)
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")
MAGICK=obrazky.nastroj()  # None = Pillow
# Fotky z mobilu: najprv otočiť podľa EXIF, rozmery až potom – ako vyrez.py, inak by tie isté zlomky boli iné miesto.
K='--kontrast' in sys.argv; A=[a for a in sys.argv[1:] if a!='--kontrast']
f,box,pre=A[0:3]; mode=A[3] if len(A)>3 else 'h'
if MAGICK is None: IM=obrazky.otvor(f); W,H=IM.size
else: W,H=map(int,subprocess.run([MAGICK,f+'[0]','-auto-orient','-format','%w %h','info:'],capture_output=True,text=True,check=True).stdout.split())
try: x0,y0,x1,y1=map(float,box.split(','))
except ValueError: sys.exit(f'Oblasť {box} musia byť štyri čísla x0,y0,x1,y1 (zlomky 0..1, desatinná bodka).')
if not (0<=x0<x1<=1 and 0<=y0<y1<=1): sys.exit(f'Oblasť {box} musia byť zlomky 0..1 (x0 < x1, y0 < y1), nie pixely.')
if mode=='v': ym=(y0+y1)/2; parts=[(x0,y0,x1,ym+0.02),(x0,ym-0.02,x1,y1)]
else: xm=(x0+x1)/2; parts=[(x0,y0,xm+0.02,y1),(xm-0.02,y0,x1,y1)]
os.makedirs(os.path.dirname(os.path.abspath(pre)),exist_ok=True)  # výstupní složka (pracovni/overeni/…) nemusí existovat
for i,(a,b,c,d) in enumerate(parts):
    o=f'{pre}_{i}.jpg'
    if MAGICK is None:
        p=IM.crop((max(0,int(a*W)),max(0,int(b*H)),min(W,int(a*W)+int((c-a)*W)),min(H,int(b*H)+int((d-b)*H))))
        obrazky.uloz_jpg(obrazky.na_sirku(obrazky.kontrast(p) if K else p,1900),o,92); print(o); continue
    subprocess.run([MAGICK,f,'-auto-orient','-crop','%dx%d+%d+%d'%((c-a)*W,(d-b)*H,a*W,b*H),'+repage',*(['-colorspace','Gray','-contrast-stretch','2%x35%'] if K else []),'-resize','1900x',o],check=True); print(o)
