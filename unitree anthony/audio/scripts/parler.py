#!/usr/bin/env python3
"""Synthèse française et lecture sur le G1 ; texte reçu sur l'entrée standard."""
import argparse
import fcntl
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import wave


def spoken_text(text):
    text = re.sub(r'```.*?```', '', text, flags=re.S)
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    text = re.sub(r'[*_`#]', '', text)
    return ' '.join(text.split())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--volume', type=int, default=80)
    parser.add_argument('--debit', type=int, default=150)
    parser.add_argument('--moteur', choices=('auto', 'piper', 'pocket', 'espeak', 'melotts'), default='auto')
    args = parser.parse_args()
    if not 1 <= args.volume <= 100:
        parser.error('Volume attendu entre 1 et 100.')
    if not 80 <= args.debit <= 220:
        parser.error('Débit attendu entre 80 et 220.')
    text = sys.stdin.read(3001)
    if len(text) > 3000 or '\0' in text:
        parser.error('Texte limité à 3000 caractères sans caractère nul.')
    text = spoken_text(text)
    if not text:
        return 0
    folder = Path(__file__).resolve().parent
    root = folder.parent if folder.name == 'scripts' else folder
    cache = root / 'cache'
    cache.mkdir(exist_ok=True)
    with (cache / 'lecture.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit('Une lecture vocale est déjà en cours sur le robot.')
        with tempfile.TemporaryDirectory(prefix='parole-', dir=str(cache)) as temp:
            wav = Path(temp) / 'reponse.wav'
            subprocess.run(
                [sys.executable, str(folder / 'generer-phrase.py'), '--texte-stdin', '--sortie', str(wav),
                 '--debit', str(args.debit), '--moteur', args.moteur],
                input=text, text=True, check=True, timeout=280 if args.moteur == 'melotts' else (190 if args.moteur == 'pocket' else 30),
            )
            with wave.open(str(wav), 'rb') as sound:
                if (sound.getframerate(), sound.getnchannels(), sound.getsampwidth()) != (16000, 1, 2):
                    raise ValueError('Format audio inattendu.')
                pcm = wav.with_suffix('.pcm')
                pcm.write_bytes(sound.readframes(sound.getnframes()))
            player = subprocess.Popen([str(root / 'build/tester-voix'), 'eth0', str(pcm), str(args.volume)])

            def stop(signum, frame):
                raise KeyboardInterrupt

            previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGINT, signal.SIGTERM)}
            try:
                result = player.wait(timeout=110)
            finally:
                if player.poll() is None:
                    player.send_signal(signal.SIGINT)
                    try:
                        player.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        player.kill()
                        player.wait()
                for sig, handler in previous.items():
                    signal.signal(sig, handler)
            return result


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit('Erreur de voix : ' + str(error))
    except KeyboardInterrupt:
        sys.exit(130)
