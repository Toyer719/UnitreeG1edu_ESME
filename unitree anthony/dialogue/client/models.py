"""Sélection globale Qwen : arrêt complet de l'ancien moteur avant chargement."""
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import urllib.request
import uuid

MODELS = {
    '2b': {'title': 'Qwen3.5 2B · Q8_0', 'file': 'qwen3.5-2b-q8_0.gguf', 'alias': 'qwen3.5:2b'},
    '4b': {'title': 'Qwen3.5 4B · Q4_K_M', 'file': 'qwen3.5-4b-q4_k_m.gguf', 'alias': 'qwen3.5:4b'},
}


class ModelBusy(RuntimeError):
    pass


class Models:
    def __init__(self, root, gate):
        self.root, self.gate = Path(root), gate
        self.lock = threading.Lock()
        self.active = None
        self.pid = None
        self.selected = self.saved()
        self.phase = 'stopped'
        self.error = ''
        self.revision = uuid.uuid4().hex

    def saved(self):
        try:
            value = (self.root / 'modele-actif.txt').read_text().strip()
            return value if value in MODELS else '2b'
        except OSError:
            return '2b'

    def status(self):
        with self.lock:
            return {'active': self.active, 'pid': self.pid, 'selected': self.selected, 'phase': self.phase,
                    'error': self.error, 'revision': self.revision,
                    'models': [{'id': key, 'title': value['title'],
                                'installed': (self.root / 'modeles' / value['file']).is_file()}
                               for key, value in MODELS.items()]}

    def request(self, model):
        if model not in MODELS:
            raise ValueError('Modèle inconnu.')
        if not (self.root / 'modeles' / MODELS[model]['file']).is_file():
            raise ValueError('Le fichier de ce modèle est absent.')
        if not self.gate.acquire(blocking=False):
            raise ModelBusy('Une réponse ou un changement de modèle est en cours. Réessaie après sa fin.')
        with self.lock:
            if self.active == model and self.phase == 'ready':
                self.gate.release()
                return
            self.selected, self.phase, self.error = model, 'loading', ''
        threading.Thread(target=self.switch, args=(model,), daemon=True).start()

    def service(self, action):
        subprocess.run(['systemctl', '--user', action, 'remi-qwen.service'],
                       check=True, capture_output=True, timeout=35)

    def engine_pids(self):
        result = []
        executable = str(self.root / 'build/bin/llama-server').encode()
        for entry in Path('/proc').glob('[0-9]*'):
            try:
                args = (entry / 'cmdline').read_bytes().split(b'\0')
                if args and args[0] == executable:
                    result.append(int(entry.name))
            except OSError:
                pass
        return result

    def switch(self, model):
        try:
            self.service('stop')  # Attend la disparition de tous les processus du service.
            with self.lock:
                self.active = None
                self.pid = None
            if self.engine_pids():
                raise RuntimeError('Un autre moteur Qwen tourne hors du service ; arrêt nécessaire avant de basculer.')
            # Évacuation ciblée du cache disque des poids inactifs, jamais de purge globale.
            for key, item in MODELS.items():
                if key != model and hasattr(os, 'posix_fadvise'):
                    try:
                        with (self.root / 'modeles' / item['file']).open('rb') as f:
                            os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                    except OSError:
                        pass
            temporary = self.root / 'modele-actif.txt.part'
            temporary.write_text(model + '\n')
            temporary.replace(self.root / 'modele-actif.txt')
            self.service('start')
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for _ in range(120):
                try:
                    with opener.open('http://127.0.0.1:18080/health', timeout=1) as response:
                        ready = json.load(response).get('status') == 'ok'
                    if ready:
                        with opener.open('http://127.0.0.1:18080/v1/models', timeout=2) as response:
                            data = json.load(response)
                        if MODELS[model]['alias'] not in [m['id'] for m in data['data']]:
                            raise RuntimeError('Le moteur chargé ne correspond pas au modèle choisi.')
                        pids = self.engine_pids()
                        if len(pids) != 1:
                            raise RuntimeError('Le moteur Qwen n’est pas unique.')
                        break
                except (OSError, ValueError, KeyError):
                    pass
                time.sleep(1)
            else:
                raise RuntimeError('Le chargement a échoué. Choisis à nouveau un modèle ; voir les journaux remi-qwen.')
            with self.lock:
                self.active, self.phase, self.revision = model, 'ready', uuid.uuid4().hex
                self.pid = pids[0]
        except Exception as error:
            try:
                self.service('stop')
            except Exception:
                pass
            with self.lock:
                self.active, self.phase, self.error = None, 'error', str(error)
                self.pid = None
        finally:
            self.gate.release()
