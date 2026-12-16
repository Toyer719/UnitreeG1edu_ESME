#!/usr/bin/env python3
"""Acquisition isolée : JPEG préfixés par leur longueur, jamais de sauvegarde disque."""
import argparse
from pathlib import Path
import signal
import struct
import subprocess
import sys
import time
import cv2
import numpy as np
from profils_uvc import choisir_profil


def read_exact(pipe, size):
    data = bytearray()
    while len(data) < size:
        chunk = pipe.read(size - len(data))
        if not chunk:
            raise EOFError('Flux natif interrompu')
        data.extend(chunk)
    return bytes(data)


def interrupted(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=('usb', 'color', 'infrared'), required=True)
    parser.add_argument('--device', required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, interrupted)
    cap = native = None
    usb_hd = args.kind == 'usb'
    profile = None
    if usb_hd:
        try:
            profile = choisir_profil(args.device)
        except OSError:
            pass
    width, height = (profile['width'],profile['height']) if profile else (640,480)
    max_width = width if profile or not usb_hd else 1920
    output_hz = 15 if usb_hd else 10
    jpeg_quality = 88 if usb_hd else 70
    next_encode = 0.0
    try:
        if args.kind == 'color':
            executable = Path(__file__).resolve().parent.parent / 'build/lire-videohub'
            native = subprocess.Popen([str(executable), 'eth0', '-', '--stream'], stdout=subprocess.PIPE)
        else:
            cap = cv2.VideoCapture(args.device, cv2.CAP_V4L2)
            if not cap.isOpened():
                raise RuntimeError('Caméra indisponible ou occupée')
            if args.kind == 'infrared':
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'GREY'))
            if usb_hd and profile:
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*profile['format']))
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                if profile['fps'] is not None:
                    cap.set(cv2.CAP_PROP_FPS, profile['fps'])
            elif not usb_hd:
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
                cap.set(cv2.CAP_PROP_FPS, 10)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        while True:
            start = time.monotonic()
            if native:
                length = struct.unpack('<I', read_exact(native.stdout, 4))[0]
                if not 4 <= length <= 8 * 1024 * 1024:
                    raise ValueError('Trame native invalide')
                image = cv2.imdecode(np.frombuffer(read_exact(native.stdout, length), dtype=np.uint8), cv2.IMREAD_COLOR)
            else:
                ok, image = cap.read()
                if not ok:
                    raise RuntimeError('Aucune image reçue')
            if image is None:
                continue
            # Lire à la cadence caméra ; ne pas accumuler de vieilles images
            # pendant que la diffusion est limitée à quinze images/s.
            now = time.monotonic()
            if usb_hd and now + 0.003 < next_encode:
                continue
            if image.shape[1] > max_width:
                image = cv2.resize(image, (max_width, round(image.shape[0] * max_width / image.shape[1])), interpolation=cv2.INTER_AREA)
            ok, encoded = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality])
            if ok:
                data = encoded.tobytes()
                sys.stdout.buffer.write(struct.pack('<I', len(data)) + data)
                sys.stdout.buffer.flush()
                next_encode = max(next_encode + 1.0/output_hz, now + 0.5/output_hz)
            if not usb_hd:
                time.sleep(max(0, 1.0/output_hz - (time.monotonic() - start)))
    except KeyboardInterrupt:
        pass
    finally:
        if cap:
            cap.release()
        if native:
            native.terminate()
            try:
                native.wait(timeout=4)
            except subprocess.TimeoutExpired:
                native.kill()
                native.wait()


if __name__ == '__main__':
    main()
