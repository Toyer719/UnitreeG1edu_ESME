#!/usr/bin/env python3
"""Interface LAN du dialogue ESME. Python standard, données et calcul sur le G1."""
import argparse
import importlib.util
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import signal
from pathlib import Path
import threading
import time
import urllib.request
from urllib.parse import urlsplit, parse_qs

from chat import clean_input, local_response, prepare_messages, speak
from dialogue_config import SAMPLING, MAX_OUTPUT_TOKENS, PROFILE_VERSION
from documentation import KnowledgeBase
from models import Models, MODELS, ModelBusy
from metrics import Metrics
from conversation import Conversation
from navigation import Navigation

ROOT = Path(__file__).resolve().parent
BUSY = threading.Lock()


def generate(question, history, database, knowledge, model='2b', spoken=False):
    started = time.monotonic()
    reply, _, _ = local_response(question, False, 150)
    if reply is not None:
        return {'reply': reply, 'sources': [], 'model_used': False, 'generation_seconds': 0}
    messages, used = prepare_messages(question, history, database, knowledge)
    if spoken:
        messages[0]['content'] += (
            '\nConversation orale : réponds directement en une ou deux phrases courtes, '
            'environ 35 mots au maximum. Reste sur la question, sans liste ni URL. '
            'Si on te demande qui tu es, présente simplement Rémi et son rôle à l’ESME.')
    payload = {'model': MODELS[model]['alias'], 'stream': False, **SAMPLING,
               'max_tokens': min(96, MAX_OUTPUT_TOKENS) if spoken else MAX_OUTPUT_TOKENS,
               'chat_template_kwargs': {'enable_thinking': False}, 'messages': messages}
    request = urllib.request.Request('http://127.0.0.1:18080/v1/chat/completions',
        data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=180) as response:
        result = json.load(response)
    reply = result['choices'][0]['message']['content']
    if not isinstance(reply, str) or not reply.strip():
        raise ValueError('Réponse vide du modèle')
    return {'reply': reply, 'sources': [{'title': d['title'], 'url': d['url']} for d in used],
            'model_used': True, 'generation_seconds': round(time.monotonic() - started, 2)}


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(500)

    def log_message(self, fmt, *args):
        pass  # Ni questions ni historique dans les journaux HTTP.

    def send(self, status, payload, mime='application/json; charset=utf-8'):
        body = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/':
            self.send(200, (ROOT / 'web.html').read_bytes(), 'text/html; charset=utf-8')
        elif path == '/health':
            self.send(200, {'status': 'ok', 'busy': BUSY.locked()})
        elif path == '/api/cameras':
            self.send(200, self.server.cameras.status() if self.server.cameras else [])
        elif path == '/api/models':
            state = self.server.models.status()
            state['resources'] = self.server.metrics.current()
            state['dialogue_profile'] = PROFILE_VERSION
            state['sampling'] = dict(SAMPLING, max_tokens=MAX_OUTPUT_TOKENS)
            state['conversation'] = self.server.conversation.status()
            self.send(200, state)
        elif path == '/api/conversation':
            try:
                after = max(0, int(parse_qs(urlsplit(self.path).query).get('after', ['0'])[0]))
            except (ValueError, TypeError):
                return self.send(400, {'error': 'Curseur invalide.'})
            self.send(200, self.server.conversation.status(self.headers.get('X-Conversation-Token', ''), after))
        elif path == '/api/metrics':
            self.send(200, self.server.metrics.current())
        elif path.startswith('/camera/') and path.endswith('.mjpg') and self.server.cameras:
            self.server.cameras.stream(self, path[8:-5])
        else:
            self.send(404, {'error': 'Page inconnue'})

    def do_POST(self):
        if self.path not in ('/chat', '/model', '/conversation/start', '/conversation/stop', '/conversation/heartbeat'):
            return self.send(404, {'error': 'Page inconnue'})
        # Les navigateurs d'autres sites ne peuvent pas déclencher une génération.
        origin = self.headers.get('Origin')
        if origin and origin != 'http://' + self.headers.get('Host', ''):
            return self.send(403, {'error': 'Origine refusée'})
        if self.headers.get_content_type() != 'application/json':
            return self.send(415, {'error': 'JSON attendu'})
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 20000:
                raise ValueError()
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError()
            if self.path in ('/conversation/stop', '/conversation/heartbeat'):
                token = data.get('token', '')
                try:
                    operation = self.server.conversation.stop if self.path.endswith('/stop') else self.server.conversation.heartbeat
                    return self.send(200, operation(token))
                except PermissionError as error:
                    return self.send(403, {'error': str(error)})
            if self.path == '/model':
                try:
                    model = data.get('model')
                    if not isinstance(model, str):
                        raise ValueError('Modèle invalide.')
                    self.server.models.request(model)
                except ModelBusy as error:
                    return self.send(409, {'error': str(error)})
                except ValueError as error:
                    return self.send(400, {'error': str(error)})
                return self.send(202, self.server.models.status())
            voice = data.get('voice', False)
            if not isinstance(voice, bool):
                raise ValueError()
            engine = data.get('engine', 'piper')
            volume = data.get('volume', 80)
            if engine not in ('piper', 'pocket', 'espeak', 'melotts') or type(volume) is not int or not 1 <= volume <= 100:
                raise ValueError()
            question = 'conversation vocale' if self.path == '/conversation/start' else data['question']
            history = data.get('history', [])
            if not isinstance(question, str) or not 1 <= len(question) <= 2000:
                raise ValueError()
            question = clean_input(question)
            if not question or not isinstance(history, list) or len(history) > 6 or len(history) % 2:
                raise ValueError()
            for i, message in enumerate(history):
                if (not isinstance(message, dict) or message.get('role') != ('user' if i % 2 == 0 else 'assistant')
                        or not isinstance(message.get('content'), str) or len(message['content']) > 4000):
                    raise ValueError()
            history = [{'role': m['role'], 'content': clean_input(m['content'])} for m in history]
            while sum(len(m['content']) for m in history) > 2400:
                del history[:2]
        except (ValueError, KeyError, TypeError):
            return self.send(400, {'error': 'Question ou historique invalide (question : 2 000 caractères maximum).'})
        if self.path == '/conversation/start':
            state = self.server.models.status()
            if state['phase'] != 'ready':
                return self.send(503, {'error': 'Le modèle n’est pas encore prêt.'})
            if data.get('model', state['active']) != state['active'] or data.get('revision', state['revision']) != state['revision']:
                return self.send(409, {'error': 'Le modèle a changé. Actualise la page.'})
            try:
                result = self.server.conversation.start(engine, volume, state['active'], state['revision'], history)
                return self.send(200, result)
            except RuntimeError as error:
                return self.send(409, {'error': str(error)})
            except ValueError as error:
                return self.send(503, {'error': str(error)})
        navigation = getattr(self.server, 'navigation', None)
        if navigation:
            action = navigation.handle(question, data.get('navigation_key'), data.get('navigation_confirmation'))
            if action:
                reply, confirmation = action
                return self.send(200, {'reply': reply, 'model_used': False, 'sources': [],
                                       'navigation_confirmation': confirmation})
        if not BUSY.acquire(blocking=False):
            return self.send(429, {'error': 'Rémi répond déjà à un visiteur. Réessaie dans quelques instants.'})
        try:
            started = time.monotonic()
            state = self.server.models.status()
            if state['phase'] != 'ready':
                return self.send(503, {'error': 'Le modèle est en cours de chargement ou indisponible.'})
            if data.get('model', state['active']) != state['active'] or data.get('revision', state['revision']) != state['revision']:
                return self.send(409, {'error': 'Le modèle a changé. Actualise la sélection et recommence une conversation.'})
            result = generate(question, history, self.server.database, self.server.knowledge, state['active'])
            result.update(model=state['active'], revision=state['revision'])
            result['resource_peak'] = self.server.metrics.peak(started, time.monotonic())
            if voice:
                try:
                    speak(result['reply'], volume=volume, engine=engine)
                except Exception:
                    result['voice_error'] = 'La lecture sur le robot a échoué. La réponse reste disponible ici.'
            result['total_seconds'] = round(time.monotonic() - started, 2)
        except Exception:
            result = {'error': 'Le modèle ne répond pas pour le moment. Réessaie dans un instant.'}
            status = 503
        else:
            status = 200
        finally:
            BUSY.release()
        self.send(status, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', required=True, help='Adresse IPv4 Wi-Fi du G1')
    parser.add_argument('--port', type=int, default=18082)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.navigation = Navigation(ROOT.parent / 'navigation-operateur.token')
    server.daemon_threads = True
    server.database = KnowledgeBase(ROOT / 'base_esme/corpus.json')
    server.knowledge = (ROOT / 'connaissances.md').read_text(encoding='utf-8')
    server.models = Models(ROOT.parent, BUSY)
    server.metrics = Metrics(server.models)
    server.conversation = Conversation(
        ROOT.parent.parent / 'audio', BUSY, server.models,
        lambda question, history, model, spoken=False: generate(
            question, history, server.database, server.knowledge, model, spoken), speak)
    server.models.request(server.models.saved())
    camera_module = ROOT.parent.parent / 'camera/scripts/camera-service.py'
    server.cameras = None
    if camera_module.is_file():
        spec = importlib.util.spec_from_file_location('remi_cameras', camera_module)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        server.cameras = module.Cameras()
    print('Dialogue REMI : http://%s:%s' % (args.host, args.port), flush=True)
    def shutdown_signal(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, shutdown_signal)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.conversation.close()
        server.metrics.stop.set()
        if server.cameras:
            server.cameras.close()
        server.server_close()


if __name__ == '__main__':
    main()
