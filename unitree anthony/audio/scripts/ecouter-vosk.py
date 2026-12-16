#!/usr/bin/env python3
"""STT français local : micro multicast G1, ouvert seulement pendant l'écoute."""
import argparse
import audioop
import fcntl
import json
import os
from pathlib import Path
import socket
import struct
import sys
import time
import wave

for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
folder = Path(__file__).resolve().parent
ROOT = folder.parent if folder.name == 'scripts' else folder


def emit(kind, **fields):
    print(json.dumps(dict(type=kind, **fields), ensure_ascii=False), flush=True)


def microphone(interface):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        ip = fcntl.ioctl(sock.fileno(), 0x8915, struct.pack('256s', interface.encode()[:15]))[20:24]
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 128 * 1024)
        sock.bind(('', 5555))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                        socket.inet_aton('239.168.123.161') + ip)
        sock.settimeout(.4)
        return sock
    except Exception:
        sock.close()
        raise


def listen(model, interface, timeout=25):
    from vosk import KaldiRecognizer
    rec = KaldiRecognizer(model, 16000)
    started = last_packet = time.monotonic()
    last_update = 0
    with microphone(interface) as sock:
        emit('listening')
        while time.monotonic() - started < timeout:
            try:
                pcm, peer = sock.recvfrom(65536)
            except socket.timeout:
                if time.monotonic() - last_packet > 4:
                    raise RuntimeError('Le flux du micro du robot est indisponible.')
                continue
            if peer[0] != '192.168.123.161' or not pcm or len(pcm) % 2:
                continue
            last_packet = time.monotonic()
            if rec.AcceptWaveform(pcm):
                text = json.loads(rec.Result()).get('text', '').strip()
                if text:
                    return text
            now = time.monotonic()
            if now - last_update >= .25:
                partial = json.loads(rec.PartialResult()).get('partial', '')
                emit('partial', text=partial, level=round(min(1., audioop.rms(pcm, 2) / 4000.), 3))
                last_update = now
        return json.loads(rec.FinalResult()).get('text', '').strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--interface', default='eth0')
    parser.add_argument('--wav', type=Path)
    args = parser.parse_args()
    from vosk import Model, KaldiRecognizer, SetLogLevel
    SetLogLevel(-1)
    started = time.monotonic()
    model = Model(str(ROOT / 'voix/vosk-model-small-fr-0.22'))
    emit('ready', load_seconds=round(time.monotonic() - started, 3))
    if args.wav:
        started = time.monotonic()
        with wave.open(str(args.wav)) as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000):
                raise ValueError('WAV attendu : PCM16 mono 16 kHz.')
            rec = KaldiRecognizer(model, 16000)
            text = []
            while True:
                pcm = wav.readframes(4000)
                if not pcm:
                    break
                if rec.AcceptWaveform(pcm):
                    text.append(json.loads(rec.Result()).get('text', ''))
            text.append(json.loads(rec.FinalResult()).get('text', ''))
        emit('final', text=' '.join(t for t in text if t).strip(),
             seconds=round(time.monotonic() - started, 3))
        return
    if not args.worker:
        parser.error('Utiliser --worker ou --wav.')
    for line in sys.stdin:
        command = json.loads(line)
        if command.get('action') != 'listen':
            break
        try:
            text = listen(model, args.interface)
            emit('final', text=text)
        except Exception:
            emit('error', error='Le micro du robot est indisponible. Vérifie la connexion interne.')
            break


if __name__ == '__main__':
    try:
        main()
    except BrokenPipeError:
        pass
    except Exception:
        emit('error', error='Le moteur de transcription français ne démarre pas.')
        sys.exit(1)
