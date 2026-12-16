#!/usr/bin/env python3
"""Serveur MeloTTS français interne : modèles persistants, synthèses sérialisées."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import sys
import threading

folder = Path(__file__).resolve().parent
root = folder.parent if folder.name == 'scripts' else folder
os.environ['HF_HOME'] = str(root / 'voix/melotts-cache')
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['REMI_MELO_BERT'] = str(root / 'voix/melotts-bert-fr')
sys.path.insert(0, str(root / 'outils/melotts'))

BUSY = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, fmt, *args):
        pass  # Ne pas journaliser le texte des visiteurs.

    def send(self, status, body, mime='application/json'):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/health':
            self.send(200, {'status': 'ready', 'engine': 'melotts', 'busy': BUSY.locked()})
        else:
            self.send(404, {'error': 'Ressource inconnue.'})

    def do_POST(self):
        if self.path != '/tts':
            return self.send(404, {'error': 'Ressource inconnue.'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 16000 or self.headers.get_content_type() != 'application/json':
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            text = data['text']
            speed = data.get('speed', 1.0)
            if (not isinstance(text, str) or not text.strip() or len(text) > 3000
                    or '\0' in text or type(speed) not in (int, float) or not .5 <= speed <= 1.5):
                raise ValueError()
        except (ValueError, TypeError, KeyError):
            return self.send(400, {'error': 'Texte ou débit invalide.'})
        if not BUSY.acquire(blocking=False):
            return self.send(429, {'error': 'Synthèse déjà en cours.'})
        try:
            audio = self.server.model.tts_to_file(
                text, self.server.model.hps.data.spk2id['FR'], speed=speed, quiet=True)
            rate = self.server.model.hps.data.sampling_rate
            if not len(audio) or len(audio) > rate * 90:
                return self.send(422, {'error': 'Audio vide ou supérieur à 90 secondes.'})
            import soundfile
            output = io.BytesIO()
            soundfile.write(output, audio, rate, format='WAV', subtype='PCM_16')
            self.send(200, output.getvalue(), 'audio/wav')
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            self.send(500, {'error': 'La synthèse MeloTTS a échoué.'})
        finally:
            BUSY.release()


def main():
    import torch
    from melo.api import TTS
    threads = int(os.environ.get('REMI_MELO_THREADS', '8'))
    if not 1 <= threads <= 8:
        raise ValueError('REMI_MELO_THREADS doit être compris entre 1 et 8.')
    torch.set_num_threads(threads)
    model = TTS(language='FR', device='cpu',
                config_path=str(root / 'voix/melotts-fr/config.json'),
                ckpt_path=str(root / 'voix/melotts-fr/checkpoint.pth'))
    # Charge aussi BERT et ses premiers calculs avant de déclarer le service prêt.
    model.tts_to_file('Bonjour.', model.hps.data.spk2id['FR'], quiet=True)
    server = ThreadingHTTPServer(('127.0.0.1', 18085), Handler)
    server.daemon_threads = True
    server.model = model
    print('MeloTTS français prêt : CPU, %d threads, 127.0.0.1:18085.' % threads, flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
