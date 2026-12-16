#!/usr/bin/env python3
"""Synthèse et mesures MeloTTS FR sur CPU, sans lecture sur le robot."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

folder = Path(__file__).resolve().parent
root = folder.parent if folder.name == 'scripts' else folder
os.environ['HF_HOME'] = str(root / 'voix/melotts-cache')
os.environ.setdefault('HF_HUB_OFFLINE', '1')
os.environ['REMI_MELO_BERT'] = str(root / 'voix/melotts-bert-fr')
sys.path.insert(0, str(root / 'outils/melotts'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--texte-stdin', action='store_true')
    parser.add_argument('--sortie', type=Path, default=root / 'echantillons/test-melotts-francais.wav')
    parser.add_argument('--mesures', type=Path)
    parser.add_argument('--threads', type=int, choices=(2, 4, 6, 8), default=4)
    parser.add_argument('--repetitions', type=int, choices=(1, 2, 3), default=2)
    args = parser.parse_args()
    text = sys.stdin.read(3001) if args.texte_stdin else 'Bonjour, voici un test de ma voix française.'
    if not text.strip() or len(text) > 3000 or '\0' in text:
        parser.error('Texte attendu : 1 à 3000 caractères.')
    started = time.monotonic()
    import torch
    import soundfile as sf
    from melo.api import TTS
    torch.set_num_threads(args.threads)
    model = TTS(language='FR', device='cpu',
                config_path=str(root / 'voix/melotts-fr/config.json'),
                ckpt_path=str(root / 'voix/melotts-fr/checkpoint.pth'))
    report = {'engine': 'MeloTTS FR', 'device': 'cpu', 'threads': args.threads,
              'load_seconds': round(time.monotonic() - started, 3),
              'characters': len(text), 'runs': []}
    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    for run in range(args.repetitions):
        torch.manual_seed(42)
        began = time.monotonic()
        audio = model.tts_to_file(text, model.hps.data.spk2id['FR'], quiet=True)
        elapsed = time.monotonic() - began
        duration = len(audio) / model.hps.data.sampling_rate
        sf.write(str(args.sortie), audio, model.hps.data.sampling_rate, subtype='PCM_16')
        row = {'run': run, 'synthesis_seconds': round(elapsed, 3),
               'audio_seconds': round(duration, 3), 'rtf': round(elapsed / duration, 3)}
        report['runs'].append(row)
        print(json.dumps(row), flush=True)
    report['peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if args.mesures:
        args.mesures.parent.mkdir(parents=True, exist_ok=True)
        args.mesures.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
