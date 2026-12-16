#!/usr/bin/env python3
"""Produit un WAV français avec eSpeak NG installé, sans lecture sonore."""
import audioop
import argparse
import ctypes
import json
from array import array
import math
from pathlib import Path
import sys
import subprocess
import time
import urllib.request
import urllib.parse
import wave


def main():
    folder = Path(__file__).resolve().parent
    root = folder.parent if folder.name == 'scripts' else folder
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--texte-stdin', action='store_true')
    parser.add_argument('--sortie', type=Path, default=root / 'echantillons' / 'test-francais.wav')
    parser.add_argument('--debit', type=int, default=150)
    parser.add_argument('--moteur', choices=('auto', 'espeak', 'piper', 'pocket', 'melotts'), default='auto')
    args = parser.parse_args()
    text = (sys.stdin.read(3001) if args.texte_stdin else
            'Bonjour, je suis le robot de l’ESME Sudria. Ceci est un test de voix française.')
    if not text.strip() or len(text) > 3000 or '\0' in text:
        parser.error('Texte attendu : 1 à 3000 caractères, sans caractère nul.')
    if not 80 <= args.debit <= 220:
        parser.error('Débit attendu entre 80 et 220.')
    destination = args.sortie
    destination.parent.mkdir(parents=True, exist_ok=True)
    if args.moteur == 'melotts':
        if not (root / 'outils/melotts-env/bin/python').is_file():
            parser.error('MeloTTS français non installé.')
        subprocess.run(['systemctl', '--user', 'start', 'remi-melotts.service'],
                       check=True, timeout=15)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(75):
            try:
                with opener.open('http://127.0.0.1:18085/health', timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError('MeloTTS ne démarre pas. Vérifier son service utilisateur.')
        request = urllib.request.Request('http://127.0.0.1:18085/tts',
            data=json.dumps({'text': ' '.join(text.split()), 'speed': args.debit / 150.0}).encode(),
            headers={'Content-Type': 'application/json'})
        with opener.open(request, timeout=180) as response:
            wav = response.read(16 * 1024 * 1024)
            if response.read(1):
                raise ValueError('Audio MeloTTS trop long.')
        destination.write_bytes(wav)
        with wave.open(str(destination), 'rb') as source:
            if (source.getnchannels(), source.getsampwidth()) != (1, 2):
                raise ValueError('Format MeloTTS inattendu.')
            pcm = source.readframes(source.getnframes())
            rate = source.getframerate()
        write_pcm(destination, pcm, rate)
        return
    if args.moteur == 'pocket':
        executable = root / 'outils/pocket-tts-env/bin/pocket-tts'
        if not executable.is_file() or not (root / 'voix/pocket-francais.valide').is_file():
            parser.error('Pocket TTS français non installé ou non validé.')
        subprocess.run(['systemctl', '--user', 'start', 'remi-pocket-tts.service'],
                       check=True, timeout=15)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(75):
            try:
                with opener.open('http://127.0.0.1:18083/health', timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError('Pocket TTS ne démarre pas. Vérifier son service utilisateur.')
        request = urllib.request.Request('http://127.0.0.1:18083/tts',
            data=urllib.parse.urlencode({'text': ' '.join(text.split())}).encode(),
            headers={'Content-Type': 'application/x-www-form-urlencoded'})
        with opener.open(request, timeout=90) as response:
            wav = response.read(24 * 1024 * 1024)
            if response.read(1):
                raise ValueError('Audio Pocket TTS trop long.')
        destination.write_bytes(wav)
        with wave.open(str(destination), 'rb') as source:
            if (source.getnchannels(), source.getsampwidth()) != (1, 2):
                raise ValueError('Format Pocket TTS inattendu.')
            rate = source.getframerate()
            pcm = source.readframes(source.getnframes())
        write_pcm(destination, pcm, rate, presence=True)
        return
    piper = root / 'outils/piper/piper'
    model = root / 'voix/fr_FR-siwis-medium.onnx'
    ready = root / 'voix/piper-francaise.validee'
    if args.moteur == 'piper' or (args.moteur == 'auto' and ready.is_file()):
        if not piper.is_file() or not model.is_file():
            parser.error('Piper ou son modèle français est absent.')
        subprocess.run(
            [str(piper), '--model', str(model), '--output_file', str(destination),
             '--length_scale', str(150.0 / args.debit)],
            input=' '.join(text.split()) + '\n', text=True, check=True, timeout=25,
        )
        with wave.open(str(destination), 'rb') as source:
            if (source.getnchannels(), source.getsampwidth()) != (1, 2):
                raise ValueError('Format Piper inattendu.')
            rate = source.getframerate()
            pcm = source.readframes(source.getnframes())
        write_pcm(destination, pcm, rate)
        print('Voix Piper française générée :', destination)
        return
    engine = ctypes.CDLL('libespeak-ng.so.1')
    engine.espeak_Initialize.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
    engine.espeak_SetVoiceByName.argtypes = [ctypes.c_char_p]
    engine.espeak_Synth.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint,
                                   ctypes.c_int, ctypes.c_uint, ctypes.c_uint,
                                   ctypes.POINTER(ctypes.c_uint), ctypes.c_void_p]
    rate = engine.espeak_Initialize(2, 0, None, 0)  # Sortie synchrone vers callback.
    if rate <= 0:
        raise RuntimeError('Initialisation eSpeak impossible.')
    chunks = []
    callback_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short),
                                    ctypes.c_int, ctypes.c_void_p)

    @callback_type
    def collect(samples, count, events):
        if samples and count > 0:
            chunks.append(ctypes.string_at(samples, count * 2))
        return 0

    try:
        engine.espeak_SetSynthCallback.argtypes = [callback_type]
        engine.espeak_SetSynthCallback(collect)
        if engine.espeak_SetVoiceByName(b'fr') != 0:
            raise RuntimeError('Voix française absente.')
        engine.espeak_SetParameter(1, args.debit, 0)  # Débit, mots/minute.
        engine.espeak_SetParameter(2, 65, 0)   # Amplitude du signal synthétisé.
        encoded = text.encode('utf-8') + b'\0'
        buffer = ctypes.create_string_buffer(encoded)
        if engine.espeak_Synth(buffer, len(encoded), 0, 1, 0, 1, None, None) != 0:
            raise RuntimeError('Synthèse vocale échouée.')
        engine.espeak_Synchronize()
    finally:
        engine.espeak_Terminate()
    write_pcm(destination, b''.join(chunks), rate)


def write_pcm(destination, pcm, rate, presence=False):
    if not pcm:
        raise RuntimeError('La synthèse a produit un signal vide.')
    if rate != 16000:
        pcm, _ = audioop.ratecv(pcm, 2, 1, rate, 16000, None)
    if presence:
        pcm = enhance_pocket(pcm)
    else:
        peak = audioop.max(pcm, 2)
        if peak:
            pcm = audioop.mul(pcm, 2, min(3.0, 0.85 * 32767 / peak))
    with wave.open(str(destination), 'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(16000)
        output.writeframes(pcm)
    print('Fichier généré :', destination)
    print('Durée : %.2f s ; PCM 16 kHz, mono, 16 bits.' % (len(pcm) / 32000))


def enhance_pocket(pcm):
    """Coupe les basses, accentue légèrement la présence et limite les pics."""
    samples = array('h')
    samples.frombytes(pcm)
    if sys.byteorder != 'little':
        samples.byteswap()
    filtered = []
    previous = high = low = 0.0
    alpha = math.exp(-2 * math.pi * 110 / 16000)
    beta = 1 - math.exp(-2 * math.pi * 1400 / 16000)
    for sample in samples:
        x = sample / 32768.0
        high = alpha * (high + x - previous)
        previous = x
        low += beta * (high - low)
        filtered.append(high + 0.4 * (high - low))
    rms = math.sqrt(sum(x*x for x in filtered) / max(1, len(filtered)))
    gain = min(6.0, 0.22 / max(rms, 1e-6))
    output = array('h', (int(0.92 * 32767 * math.tanh(x * gain / 0.92)) for x in filtered))
    if sys.byteorder != 'little':
        output.byteswap()
    return output.tobytes()


if __name__ == '__main__':
    main()
