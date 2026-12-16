"""Acquisition partagée à la demande ; aucun périphérique ouvert sans spectateur."""
from collections import deque
import fcntl
import os
from pathlib import Path
import select
import signal
import socket
import struct
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parent.parent


def devices():
    result = {}
    for p in sorted(Path('/sys/class/video4linux').glob('video*')):
        try:
            with open('/dev/' + p.name, 'rb', buffering=0) as fd:
                query = bytearray(104)
                fcntl.ioctl(fd, 0x80685600, query)
                caps, device_caps = struct.unpack_from('II', query, 84)
                if not ((device_caps if caps & 0x80000000 else caps) & 1):
                    continue
                formats = []
                for index in range(20):
                    fmt = bytearray(64)
                    struct.pack_into('II', fmt, 0, index, 1)
                    try:
                        fcntl.ioctl(fd, 0xc0405602, fmt)
                    except OSError:
                        break
                    formats.append(bytes(fmt[44:48]))
            name = (p / 'name').read_text()
            if 'RealSense' not in name and any(f in formats for f in (b'MJPG', b'YUYV')):
                kind = 'usb'
            elif 'RealSense' in name and b'GREY' in formats:
                kind = 'infrared'
            elif 'RealSense' in name and b'YUYV' in formats:
                kind = 'color'
            else:
                continue
            result[kind] = '/dev/' + p.name
        except OSError:
            pass
    return result


def terminate(process):
    if process is None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
    except ProcessLookupError:
        pass


class Camera:
    def __init__(self, kind, title):
        self.kind, self.title = kind, title
        self.condition = threading.Condition()
        self.process = None
        self.viewers = 0
        self.frame = None
        self.sequence = 0
        self.error = ''
        self.times = deque(maxlen=30)

    def status(self, inventory):
        with self.condition:
            fps = ((len(self.times) - 1) / (self.times[-1] - self.times[0])) if len(self.times) > 1 else 0
            title = self.title
            if self.kind == 'usb' and self.kind in inventory:
                try:
                    title = (Path('/sys/class/video4linux') / Path(inventory[self.kind]).name / 'name').read_text().strip()
                except OSError:
                    pass
            return {'id': self.kind, 'title': title, 'available': self.kind in inventory,
                    'viewers': self.viewers, 'running': self.process is not None,
                    'fps': round(fps, 1) if self.viewers else 0, 'error': self.error}

    def subscribe(self):
        with self.condition:
            if self.process is None:
                device = devices().get(self.kind)
                if not device:
                    raise RuntimeError('Caméra non détectée')
                self.frame, self.error = None, ''
                self.times.clear()
                process = subprocess.Popen([sys.executable, str(ROOT / 'scripts/camera-worker.py'),
                    '--kind', self.kind, '--device', device], stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, start_new_session=True)
                self.process = process
                threading.Thread(target=self.read, args=(process,), daemon=True).start()
            self.viewers += 1

    def unsubscribe(self):
        process = None
        with self.condition:
            self.viewers = max(0, self.viewers - 1)
            if self.viewers == 0:
                process, self.process = self.process, None
                self.frame = None
                self.error = ''
                self.times.clear()
                self.condition.notify_all()
        terminate(process)

    def read(self, process):
        def exact(size):
            data = bytearray()
            while len(data) < size:
                chunk = process.stdout.read(size - len(data))
                if not chunk:
                    raise EOFError()
                data.extend(chunk)
            return bytes(data)
        try:
            while True:
                length = struct.unpack('<I', exact(4))[0]
                if not 4 <= length <= 1024 * 1024:
                    raise ValueError()
                frame = exact(length)
                with self.condition:
                    if self.process is not process:
                        return
                    self.frame = frame
                    self.sequence += 1
                    self.times.append(time.monotonic())
                    self.condition.notify_all()
        except (EOFError, OSError, ValueError):
            with self.condition:
                if self.process is process and self.viewers:
                    self.error = 'Flux interrompu. Désactive puis réactive cette caméra.'
                    self.condition.notify_all()
        finally:
            process.stdout.close()


class Cameras:
    def __init__(self):
        self.items = {kind: Camera(kind, title) for kind, title in (
            ('usb', 'Caméra USB e-con'), ('color', 'Caméra de tête · couleur'),
            ('infrared', 'Caméra de tête · infrarouge'))}

    def status(self):
        inventory = devices()
        return [camera.status(inventory) for camera in self.items.values()]

    def stream(self, handler, kind):
        camera = self.items.get(kind)
        if camera is None:
            return handler.send(404, {'error': 'Caméra inconnue'})
        try:
            camera.subscribe()
        except (OSError, RuntimeError):
            return handler.send(503, {'error': 'Caméra indisponible'})
        try:
            handler.connection.settimeout(4)
            handler.send_response(200)
            handler.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=remiframe')
            handler.send_header('Cache-Control', 'no-store')
            handler.send_header('X-Content-Type-Options', 'nosniff')
            handler.send_header('Connection', 'close')
            handler.end_headers()
            sequence = -1
            while True:
                # Détecte aussi la fermeture d'un onglet pendant le démarrage de la caméra.
                readable, _, _ = select.select([handler.connection], [], [], 0)
                if readable and not handler.connection.recv(1, socket.MSG_PEEK):
                    break
                with camera.condition:
                    camera.condition.wait_for(lambda: camera.sequence != sequence or camera.error, timeout=0.5)
                    if camera.error:
                        break
                    frame = camera.frame
                    changed = camera.sequence != sequence
                    sequence = camera.sequence
                if not frame or not changed:
                    time.sleep(0.02)
                    continue
                handler.wfile.write(b'--remiframe\r\nContent-Type: image/jpeg\r\nContent-Length: ' +
                                    str(len(frame)).encode() + b'\r\n\r\n' + frame + b'\r\n')
                handler.wfile.flush()
        except (OSError, TimeoutError):
            pass
        finally:
            camera.unsubscribe()

    def close(self):
        for camera in self.items.values():
            with camera.condition:
                process, camera.process = camera.process, None
                camera.condition.notify_all()
            terminate(process)
