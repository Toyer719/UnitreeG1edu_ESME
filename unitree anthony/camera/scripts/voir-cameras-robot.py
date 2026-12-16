#!/usr/bin/env python3
"""Visionneuse de test locale : caméras V4L2 du G1, sans action sur les moteurs."""
import argparse
import fcntl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import struct
import subprocess
import threading
import time

import cv2


def discover():
    cameras = []
    for entry in sorted(Path('/sys/class/video4linux').glob('video*')):
        device = '/dev/' + entry.name
        fd = None
        try:
            fd = os.open(device, os.O_RDONLY | os.O_NONBLOCK)
            query = bytearray(104)
            fcntl.ioctl(fd, 0x80685600, query)  # VIDIOC_QUERYCAP
            caps, device_caps = struct.unpack_from('II', query, 84)
            if not ((device_caps if caps & 0x80000000 else caps) & 1):
                continue  # Les interfaces de métadonnées ne sont pas des caméras.
            formats = []
            for index in range(20):
                fmt = bytearray(64)
                struct.pack_into('II', fmt, 0, index, 1)
                try:
                    fcntl.ioctl(fd, 0xc0405602, fmt)  # VIDIOC_ENUM_FMT
                except OSError:
                    break
                formats.append(bytes(fmt[44:48]).decode('ascii', errors='replace'))
            name = (entry / 'name').read_text().strip()
            if 'See3CAM' in name:
                title = 'Caméra USB e-con · See3CAM'
            elif 'GREY' in formats:
                title = 'Caméra de tête · infrarouge'
            elif formats and all(f == 'Z16 ' for f in formats):
                # La profondeur nécessite un décodage spécifique ; ne pas l'ouvrir comme du RGB.
                cameras.append({'device': device, 'title': 'Caméra de tête · profondeur',
                                'formats': formats, 'depth': True})
                continue
            else:
                title = 'Caméra de tête · couleur' if 'RealSense' in name else name
            info = {'device': device, 'title': title, 'formats': formats}
            if title == 'Caméra de tête · couleur':
                info['source'] = 'videohub'
            cameras.append(info)
        except OSError:
            continue
        finally:
            if fd is not None:
                os.close(fd)
    return cameras


class Camera:
    def __init__(self, info, folder):
        self.info = dict(info, ready=False, error='', updated=0)
        self.jpeg = None
        self.stop = threading.Event()
        self.folder = folder
        self.saved = False
        self.process = None
        self.lock = threading.Lock()
        if info.get('depth'):
            self.info['error'] = 'Flux Z16 détecté ; affichage de profondeur à ajouter séparément.'
        else:
            target = self.capture_native if info.get('source') == 'videohub' else self.capture
            threading.Thread(target=target, daemon=True).start()

    def capture_native(self):
        root = Path(__file__).resolve().parent.parent
        executable = root / 'build/lire-videohub'
        if not executable.is_file():
            with self.lock:
                self.info['error'] = 'Le lecteur du service vidéo natif doit être compilé.'
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        destination = self.folder / 'tete-couleur-native.jpg'
        self.process = subprocess.Popen([str(executable), 'eth0', str(destination), '--watch'],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            while not self.stop.wait(0.5):
                if self.process.poll() is not None:
                    raise RuntimeError('Le lecteur videohub s’est arrêté.')
                if not destination.is_file() or time.time() - destination.stat().st_mtime > 10:
                    with self.lock:
                        self.info.update(ready=False, error='Attente d’une image du service videohub…')
                    continue
                jpeg = destination.read_bytes()
                # Vérifie le décodage et récupère les dimensions, sans altérer le JPEG natif.
                import numpy as np
                image = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
                if image is None:
                    continue
                with self.lock:
                    self.jpeg = jpeg
                    self.info.update(ready=True, error='', updated=destination.stat().st_mtime,
                                     width=image.shape[1], height=image.shape[0])
        except Exception as error:
            with self.lock:
                self.info.update(ready=False, error=str(error))
        finally:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()

    def capture(self):
        cap = cv2.VideoCapture(self.info['device'], cv2.CAP_V4L2)
        try:
            if not cap.isOpened():
                raise RuntimeError('Flux non disponible en accès direct : un service natif peut déjà l’utiliser.')
            if 'GREY' in self.info['formats']:
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'GREY'))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_FPS, 5)
            count = 0
            while not self.stop.is_set():
                ok, image = cap.read()
                if not ok or image is None:
                    raise RuntimeError('Aucune image reçue de ce flux.')
                if image.dtype.name != 'uint8':
                    raise RuntimeError('Format brut non pris en charge par cette visionneuse.')
                ok, encoded = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, 78])
                if not ok:
                    continue
                jpeg = encoded.tobytes()
                with self.lock:
                    self.jpeg = jpeg
                    self.info.update(ready=True, error='', updated=time.time(),
                                     width=image.shape[1], height=image.shape[0])
                count += 1
                if count >= 5 and not self.saved:
                    self.folder.mkdir(parents=True, exist_ok=True)
                    (self.folder / (Path(self.info['device']).name + '.jpg')).write_bytes(jpeg)
                    self.saved = True
                self.stop.wait(0.2)
        except Exception as error:
            with self.lock:
                self.info.update(ready=False, error=str(error))
        finally:
            cap.release()


PAGE = '''<!doctype html><html lang="fr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Caméras de Rémi</title>
<style>body{background:#111c30;color:#edf2ff;font:16px system-ui;margin:24px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:20px}article{background:#20304b;padding:18px;border-radius:14px}img{width:100%;min-height:150px;object-fit:contain;background:#080d17}small{color:#bccbe1}h2{font-size:18px}p{line-height:1.5}</style>
<h1>Les caméras de Rémi</h1><p>Images du robot via SSH · test indépendant du chat · aucune analyse par Qwen.</p>
<main id="cameras"></main><p id="status"></p><script>
let built=false;
async function refresh(){try{const r=await fetch('/api/cameras');const data=await r.json();if(!built){for(let i=0;i<data.length;i++){const a=document.createElement('article');const h=document.createElement('h2');h.textContent=data[i].title;const img=document.createElement('img');img.id='img'+i;img.alt=data[i].title;const p=document.createElement('p');p.id='info'+i;a.append(h,img,p);document.getElementById('cameras').append(a);}built=true;}for(let i=0;i<data.length;i++){const c=data[i];document.getElementById('info'+i).textContent=c.device+' · '+(c.ready?c.width+' × '+c.height:c.error||'Ouverture…');if(c.ready)document.getElementById('img'+i).src='/frame/'+i+'.jpg?t='+Date.now();}document.getElementById('status').textContent='';}catch(e){document.getElementById('status').textContent='Connexion au robot interrompue.';}setTimeout(refresh,1000);}refresh();
</script></html>'''


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = self.path.split('?')[0]
        status, mime = 200, 'text/html; charset=utf-8'
        if path == '/':
            body = PAGE.encode()
        elif path == '/api/cameras':
            rows = []
            for camera in self.server.cameras:
                with camera.lock:
                    rows.append(dict(camera.info))
            body, mime = json.dumps(rows).encode(), 'application/json'
        elif path.startswith('/frame/'):
            try:
                index = int(path[7:-4])
                if not 0 <= index < len(self.server.cameras):
                    raise ValueError()
                camera = self.server.cameras[index]
                with camera.lock:
                    body = camera.jpeg
                if body is None:
                    raise ValueError()
                mime = 'image/jpeg'
            except (ValueError, IndexError):
                status, body = 404, b'Image indisponible'
        else:
            status, body = 404, b'Page inconnue'
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=18084)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    server.daemon_threads = True
    server.cameras = [Camera(info, root / 'captures') for info in discover()]
    print('Visionneuse locale : http://127.0.0.1:%s' % args.port, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for camera in server.cameras:
            camera.stop.set()
            if camera.process is not None and camera.process.poll() is None:
                camera.process.terminate()
                try:
                    camera.process.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    camera.process.kill()
                    camera.process.wait()
        server.server_close()


if __name__ == '__main__':
    main()
