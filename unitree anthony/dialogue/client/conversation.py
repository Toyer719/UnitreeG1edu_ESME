"""Conversation vocale locale, un visiteur et un tour de parole à la fois."""
from collections import deque
import hmac
import json
from pathlib import Path
import queue
import subprocess
import threading
import time
import uuid


class Session:
    def __init__(self, engine, volume, model, revision, history):
        self.token = uuid.uuid4().hex + uuid.uuid4().hex
        self.engine, self.volume = engine, volume
        self.model, self.revision = model, revision
        self.history = list(history)
        self.cancel = threading.Event()
        self.done = threading.Event()
        self.heartbeat = self.created = time.monotonic()
        self.active, self.phase = True, 'loading'
        self.phase_since = self.created
        self.partial, self.level, self.error = '', 0., ''
        self.events, self.sequence = deque(maxlen=48), 0
        self.process = None


class Conversation:
    def __init__(self, audio_root, gate, models, generate, speak):
        self.root = Path(audio_root)
        self.gate, self.models = gate, models
        self.generate, self.speak = generate, speak
        self.lock = threading.RLock()
        self.session = None

    def _owner(self, token):
        return bool(self.session and isinstance(token, str) and token and token.isascii() and len(token) <= 128
                    and hmac.compare_digest(token, self.session.token))

    def status(self, token='', after=0):
        with self.lock:
            s = self.session
            if not s:
                return {'active': False, 'phase': 'stopped', 'owner': False}
            owner = self._owner(token)
            result = {'active': s.active, 'phase': s.phase, 'owner': owner}
            if owner:
                result.update(partial=s.partial, level=s.level, error=s.error,
                              phase_seconds=round(time.monotonic() - s.phase_since, 1),
                              engine=s.engine, events=[dict(e) for e in s.events if e['id'] > after])
            return result

    def start(self, engine, volume, model, revision, history):
        if not (self.root / 'outils/vosk-env/bin/python').is_file():
            raise ValueError('La transcription française n’est pas installée.')
        if not self.gate.acquire(blocking=False):
            raise RuntimeError('Rémi est déjà occupé. Réessaie dans un instant.')
        try:
            with self.lock:
                s = Session(engine, volume, model, revision, history)
                self.session = s
                threading.Thread(target=self._run, args=(s,), daemon=True).start()
                threading.Thread(target=self._watch, args=(s,), daemon=True).start()
                return dict(self.status(s.token), token=s.token)
        except Exception:
            self.gate.release()
            raise

    def heartbeat(self, token):
        with self.lock:
            if not self._owner(token):
                raise PermissionError('Cette conversation appartient à une autre page.')
            self.session.heartbeat = time.monotonic()
            return self.status(token)

    def stop(self, token):
        with self.lock:
            if not self._owner(token):
                raise PermissionError('Cette conversation appartient à une autre page.')
            self._cancel(self.session)
            return self.status(token)

    def close(self):
        with self.lock:
            s = self.session
            if s:
                self._cancel(s)
        if s:
            s.done.wait(timeout=8)

    def _cancel(self, s):
        s.cancel.set()
        if s.active:
            s.phase, s.phase_since = 'stopping', time.monotonic()
        s.partial, s.level = '', 0.
        if s.process and s.process.poll() is None:
            try:
                s.process.terminate()  # Uniquement le processus STT, aucun client moteur.
            except ProcessLookupError:
                pass

    def _phase(self, s, phase):
        with self.lock:
            if not s.cancel.is_set():
                s.phase, s.phase_since = phase, time.monotonic()
                s.partial, s.level = '', 0.

    def _event(self, s, kind, **fields):
        with self.lock:
            if not s.cancel.is_set():
                s.sequence += 1
                s.events.append(dict(id=s.sequence, type=kind, **fields))

    def _watch(self, s):
        while not s.done.wait(.5):
            with self.lock:
                now = time.monotonic()
                if now - s.heartbeat > 25 or now - s.created > 900:
                    s.error = 'Conversation arrêtée : page déconnectée ou durée maximale atteinte.'
                    self._cancel(s)
                    return

    def _run(self, s):
        process = None
        reader = None
        try:
            with self.lock:
                if s.cancel.is_set():
                    return
                process = subprocess.Popen(
                    [str(self.root / 'outils/vosk-env/bin/python'),
                     str(self.root / 'scripts/ecouter-vosk.py'), '--worker'],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    text=True, bufsize=1)
                s.process = process
            events = queue.Queue()

            def read_events():
                try:
                    for line in process.stdout:
                        events.put(json.loads(line))
                except (OSError, ValueError):
                    pass
                finally:
                    events.put({'type': 'closed'})

            reader = threading.Thread(target=read_events, daemon=True)
            reader.start()

            def next_event(timeout=40):
                deadline = time.monotonic() + timeout
                while not s.cancel.is_set():
                    try:
                        event = events.get(timeout=.3)
                    except queue.Empty:
                        if time.monotonic() > deadline:
                            raise RuntimeError('Le micro ne répond pas dans le délai prévu.')
                        continue
                    if event['type'] in ('error', 'closed'):
                        raise RuntimeError(event.get('error', 'Le moteur de transcription s’est arrêté.'))
                    return event
                return None

            ready = next_event()
            if not ready or ready['type'] != 'ready':
                return
            last_turn = time.monotonic()
            while not s.cancel.is_set():
                self._phase(s, 'listening')
                process.stdin.write('{"action":"listen"}\n')
                process.stdin.flush()
                text = ''
                while not s.cancel.is_set():
                    event = next_event()
                    if not event:
                        break
                    if event['type'] == 'partial':
                        with self.lock:
                            s.partial, s.level = event.get('text', ''), event.get('level', 0.)
                    elif event['type'] == 'final':
                        text = event.get('text', '').strip()
                        break
                if s.cancel.is_set():
                    break
                if len(text) < 2:
                    if time.monotonic() - last_turn > 90:
                        with self.lock:
                            s.error = 'Conversation arrêtée : aucune parole détectée.'
                        break
                    continue
                # Le worker ferme son socket micro AVANT d'émettre final et attend ici.
                self._event(s, 'question', text=text)
                self._phase(s, 'thinking')
                state = self.models.status()
                if state['phase'] != 'ready' or state['revision'] != s.revision:
                    raise RuntimeError('Le modèle a changé. Relance la conversation.')
                began = time.monotonic()
                reply = self.generate(text, s.history, s.model, spoken=True)
                if s.cancel.is_set():
                    break
                self._event(s, 'answer', reply=reply['reply'], sources=reply.get('sources', []),
                            generation_seconds=reply.get('generation_seconds', 0),
                            model=s.model)
                s.history.extend([{'role': 'user', 'content': text},
                                  {'role': 'assistant', 'content': reply['reply']}])
                while len(s.history) > 6 or sum(len(m['content']) for m in s.history) > 2400:
                    del s.history[:2]
                self._phase(s, 'speaking')
                self.speak(reply['reply'], volume=s.volume, engine=s.engine, cancel_event=s.cancel)
                if s.cancel.wait(.7):
                    break
                self._event(s, 'turn_done', total_seconds=round(time.monotonic() - began, 2))
                last_turn = time.monotonic()
        except Exception as error:
            with self.lock:
                if not s.cancel.is_set():
                    s.error = str(error) if isinstance(error, RuntimeError) else 'La conversation vocale s’est interrompue.'
        finally:
            if process:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                if process.stdin:
                    try:
                        process.stdin.close()
                    except OSError:
                        pass
                if reader:
                    reader.join(timeout=1)
                if process.stdout:
                    process.stdout.close()
            with self.lock:
                s.active, s.phase = False, 'stopped'
                s.partial, s.level = '', 0.
                s.history.clear()
                s.events.clear()
                s.done.set()
            self.gate.release()
