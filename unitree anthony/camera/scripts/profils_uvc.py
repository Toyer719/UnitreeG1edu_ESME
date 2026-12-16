"""Choix d'un mode UVC annoncé par la caméra, sans liste de modèles matériels."""
import fcntl
import struct


def tailles(fd, pixel):
    for index in range(100):
        value=bytearray(44)
        struct.pack_into('I',value,0,index);value[4:8]=pixel
        try:fcntl.ioctl(fd,0xc02c564a,value)
        except OSError:return
        kind=struct.unpack_from('I',value,8)[0]
        if kind==1:
            yield struct.unpack_from('II',value,12)
        elif kind in (2,3):
            minw,maxw,stepw,minh,maxh,steph=struct.unpack_from('IIIIII',value,12)
            for w,h in [(1920,1080),(1280,960),(1280,720),(960,720),(800,600),(640,480),(minw,minh)]:
                if minw<=w<=maxw and minh<=h<=maxh and (w-minw)%max(stepw,1)==0 and (h-minh)%max(steph,1)==0:
                    yield w,h


def cadences(fd,pixel,w,h):
    rates=[]
    for index in range(100):
        value=bytearray(52)
        struct.pack_into('I',value,0,index);value[4:8]=pixel
        struct.pack_into('II',value,8,w,h)
        try:fcntl.ioctl(fd,0xc034564b,value)
        except OSError:break
        kind=struct.unpack_from('I',value,16)[0]
        if kind in (1,2,3):
            n,d=struct.unpack_from('II',value,20)
            if n and d:rates.append(d/n)
    return rates


def lire_modes(device):
    modes=[]
    with open(device,'rb',buffering=0) as fd:
        for index in range(30):
            value=bytearray(64);struct.pack_into('II',value,0,index,1)
            try:fcntl.ioctl(fd,0xc0405602,value)
            except OSError:break
            pixel=bytes(value[44:48])
            if pixel not in (b'MJPG',b'YUYV'):continue
            for w,h in tailles(fd,pixel):
                if not 0<w<=1920 or not 0<h<=1080:continue
                rates=cadences(fd,pixel,w,h)
                # Choisir une cadence réellement annoncée, proche de 30 Hz.
                fps=min(rates,key=lambda rate:abs(rate-30)) if rates else None
                modes.append({'format':pixel.decode(),'width':w,'height':h,'fps':fps})
    return modes


def selectionner(modes):
    if not modes:return None
    fluides=[p for p in modes if p['fps'] is not None and p['fps']>=15]
    connus=[p for p in modes if p['fps'] is not None]
    candidats=fluides or connus or modes
    # Sans mode >=15 Hz : privilégier la cadence, pas une grande image à 5 Hz.
    def score(p):
        pixels=p['width']*p['height']
        if fluides:return pixels,p['format']=='MJPG',-abs(p['fps']-30)
        return p['fps'] or 0,pixels,p['format']=='MJPG'
    return max(candidats,key=score)


def choisir_profil(device):
    return selectionner(lire_modes(device))
