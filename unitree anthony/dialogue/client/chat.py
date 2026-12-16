#!/usr/bin/env python3
"""Chat textuel local ou via tunnel SSH ; bibliothèque standard uniquement."""
import argparse
import json
import os
import re
from pathlib import Path
import subprocess
import signal
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse
from datetime import date

from documentation import KnowledgeBase, references
from dialogue_config import SAMPLING, MAX_OUTPUT_TOKENS, CONTEXT_CHARS, WELCOME_PROMPT

try:
    import readline  # Navigation avec les flèches, historique uniquement en mémoire.
except ImportError:
    readline = None

ROOT = Path(__file__).resolve().parent


def clean_input(text):
    text = re.sub(r'\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)', '', text)
    text = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', text)
    return ''.join(c for c in text if c.isprintable() or c == '\t').strip()


def unquote(text):
    text = text.strip()
    for left, right in [('"', '"'), ("'", "'"), ('«', '»'), ('“', '”')]:
        if len(text) >= 2 and text.startswith(left) and text.endswith(right):
            return text[1:-1].strip()
    return text


def local_response(question, repeat_next, rate):
    """Commandes de dialogue déterministes, indépendantes des réponses du modèle."""
    if repeat_next:
        return unquote(question), False, rate
    key = question.casefold().rstrip(' .!?').replace('’', "'")
    if key in {'/lent', 'parle lentement', 'parle lentement stp', 'parle plus lentement',
               'parle plus lentement stp', "parle lentement s'il te plaît", 'parle moins vite'}:
        return 'D’accord, je parle plus lentement.', False, 110
    if key in {'/normal', 'parle normalement', 'reprends une vitesse normale'}:
        return 'D’accord, je reprends un débit normal.', False, 150
    if key in {'/rapide', 'parle plus vite'}:
        return 'D’accord, je parle plus vite.', False, 180
    if key in {'tu peux répéter ma phrase', 'tu peux repeter ma phrase',
               'répète ma prochaine phrase', 'repete ma prochaine phrase',
               'ok ma prochaine phrase tu repete', 'ok ma prochaine phrase tu répètes',
               'répète la prochaine phrase', 'repete la prochaine phrase', '/repeter'}:
        return 'D’accord, écris la phrase à répéter.', True, rate
    match = re.fullmatch(r'(?:dis|dit|répète|repete)(?:\s*:\s*|\s+)(.+)', question, re.I)
    if match:
        return unquote(match.group(1)), False, rate
    return None, False, rate


def speak(text, volume=80, rate=150, engine='auto', cancel_event=None):
    """Lecture locale sur la Jetson ; le texte n'est jamais interpolé dans un shell."""
    script = ROOT.parent.parent / 'audio/scripts/parler.py'
    if not script.is_file():
        raise RuntimeError('Le module audio local du robot est absent.')
    if engine not in ('auto', 'piper', 'pocket', 'espeak', 'melotts'):
        raise ValueError('Moteur vocal inconnu.')
    command = [sys.executable, str(script), '--volume', str(int(volume)), '--moteur', engine]
    if rate != 150:
        command.extend(['--debit', str(int(rate))])
    timeout = 400 if engine == 'melotts' else (310 if engine == 'pocket' else 135)
    if cancel_event is None:
        result = subprocess.run(command, input=text, text=True, capture_output=True, timeout=timeout)
    else:
        if cancel_event.is_set():
            return
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, start_new_session=True)
        started, interrupted, input_text = time.monotonic(), None, text
        try:
            while True:
                now = time.monotonic()
                if interrupted is None and (cancel_event.is_set() or now - started > timeout):
                    try:
                        os.killpg(process.pid, signal.SIGINT)
                    except ProcessLookupError:
                        pass
                    interrupted = now
                if interrupted is not None and now - interrupted > 6:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                try:
                    output, errors = process.communicate(input=input_text, timeout=.2)
                    break
                except subprocess.TimeoutExpired:
                    input_text = None
            if cancel_event.is_set():
                return
            result = subprocess.CompletedProcess(command, process.returncode, output, errors)
        finally:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGINT)
                except ProcessLookupError:
                    pass
                try:
                    process.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()[-500:]
        raise RuntimeError(detail or 'Le service de voix a échoué.')


def system_prompt(knowledge):
    return WELCOME_PROMPT + '\n\nREPÈRES SUR LE PROJET ET L’ÉCOLE :\n' + knowledge


def prepare_messages(question, history, database, knowledge):
    selected = database.search(question, history)
    context = database.context(selected, max_chars=max(0, CONTEXT_CHARS - len(knowledge)))
    used = [d for d in selected if '[' + d['id'] + '] ' in context]
    facts = knowledge + '\n\nREPÈRES UTILES POUR CETTE QUESTION :\n' + (context or
        'Pas de fiche spécifique. Répondre normalement pour une explication générale ; ne pas inventer de fait propre à l’école.')
    system = {'role': 'system', 'content':
              'Date : ' + date.today().isoformat() + '\n' + system_prompt(facts)}
    if re.search(r'\b(nom|qui|comment.*appelle)\b', question, re.I) and re.search(r'\b(prof\w*|enseignant\w*)\b', question, re.I):
        system['content'] += (
            '\nCette question demande l’identité d’un enseignant, absente des repères. '
            'Réponds en une phrase utile : proposer de demander ce nom à l’équipe pédagogique de la majeure. '
            'Ne donne ni nom inventé ni explication de confidentialité, ne parle pas de tes fiches.')
    return [system] + history + [{'role': 'user', 'content': question}], used


def answer(url, model, messages, api='ollama'):
    payload = {
        "model": model, "messages": messages, "stream": True, "think": False,
        "options": dict(SAMPLING, num_ctx=4096, num_predict=MAX_OUTPUT_TOKENS),
        "keep_alive": "10m",
    }
    endpoint = '/api/chat'
    if api == 'llamacpp':
        endpoint = '/v1/chat/completions'
        payload = {
            'model': model, 'messages': messages, 'stream': True,
            **SAMPLING, 'max_tokens': MAX_OUTPUT_TOKENS,
            'chat_template_kwargs': {'enable_thinking': False},
        }
    request = urllib.request.Request(
        url.rstrip('/') + endpoint,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    chunks = []
    finished = False
    with urllib.request.urlopen(request, timeout=180) as response:
        for line in response:
            if not line.strip():
                continue
            if api == 'llamacpp':
                if not line.startswith(b'data:'):
                    continue
                line = line[5:].strip()
                if line == b'[DONE]':
                    finished = True
                    break
            event = json.loads(line)
            if event.get('error'):
                raise ValueError(event['error'])
            if api == 'llamacpp':
                choices = event.get('choices', [])
                chunk = (choices[0].get('delta', {}).get('content') or '') if choices else ''
            else:
                chunk = event.get('message', {}).get('content', '')
            print(chunk, end='', flush=True)
            chunks.append(chunk)
            if event.get('done'):
                finished = True
                break
    if not finished:
        raise ValueError('Réponse interrompue avant sa fin.')
    result = ''.join(chunks)
    if not result.strip():
        raise ValueError('Le modèle a renvoyé une réponse vide.')
    print()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:11434')
    parser.add_argument('--model', default='qwen3.5:2b')
    parser.add_argument('--api', choices=('ollama', 'llamacpp'), default='ollama')
    parser.add_argument('--robot', '--local-robot', dest='robot', action='store_true',
                        help='Dialogue intégralement local sur la Jetson')
    parser.add_argument('--voix', action='store_true', help='Lire les réponses sur le haut-parleur du G1')
    parser.add_argument('--sans-voix', dest='voix', action='store_false')
    parser.set_defaults(voix=False)
    parser.add_argument('--volume-voix', type=int, default=80)
    parser.add_argument('--debit-voix', type=int, default=150)
    parser.add_argument('--knowledge', type=Path, default=ROOT / 'connaissances.md')
    parser.add_argument('--corpus', type=Path, default=ROOT / 'base_esme/corpus.json')
    args = parser.parse_args()
    if args.robot:
        if not (ROOT.parent / 'build/bin/llama-server').is_file():
            parser.error('Le mode robot doit être exécuté sur la Jetson. Depuis le PC, utiliser lanceurs/robot/lancer-chat-robot.sh.')
        if args.api != 'llamacpp' or urlparse(args.url).hostname not in {'127.0.0.1', 'localhost', '::1'}:
            parser.error('Le mode robot utilise llama.cpp sur une adresse de boucle locale.')
    if args.voix and not args.robot:
        parser.error('--voix nécessite le mode --robot.')
    if not 1 <= args.volume_voix <= 100:
        parser.error('--volume-voix doit être compris entre 1 et 100.')
    if not 80 <= args.debit_voix <= 220:
        parser.error('--debit-voix doit être compris entre 80 et 220.')
    try:
        knowledge = args.knowledge.read_text(encoding='utf-8')
        database = KnowledgeBase(args.corpus)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    if len(knowledge) > 6000:
        parser.error('Garder la base sous 6000 caractères pour cette première version.')
    history = []
    repeat_next = False
    last_documents = []
    print(f'Accueil ESME — {args.model}\n/reset : nouvelle conversation ; /quit : quitter')
    print(f'Serveur de dialogue : {args.url}')
    print('Exécution sur le robot : documents ESME, recherche, Qwen et voix locaux.' if args.robot
          else 'Calcul : serveur de test sur le PC.')
    print('Dialogue texte · aucun accès aux capteurs ou aux moteurs.')
    if args.robot:
        print('Voix : ' + ('activée' if args.voix else 'désactivée') +
              ' · /voix on ou /voix off pour changer.')
    print('Écrivez votre message après « Vous > », puis appuyez sur Entrée.')
    print('/lent, /normal, /rapide : débit vocal ; dis TEXTE : répétition exacte.')
    print(f'Informations ESME : collecte du {database.collected_at}. /sources : références du dernier échange.')
    while True:
        try:
            question = clean_input(input('\nVous > '))
            if question in ('/quit', '/exit'):
                return 0
            if question == '/reset':
                history.clear()
                repeat_next = False
                last_documents = []
                print('Conversation réinitialisée.')
                continue
            if question == '/sources':
                print(references(last_documents) or 'Aucun document sélectionné pour le dernier échange.')
                continue
            if question in ('/voix on', '/voix off'):
                if not args.robot:
                    print('La voix du robot est disponible en mode --robot.')
                else:
                    args.voix = question.endswith('on')
                    print('Voix ' + ('activée.' if args.voix else 'désactivée.'))
                continue
            if not question:
                continue
            if len(question) > 2000:
                print('Merci de limiter la question à 2000 caractères.')
                continue
            user = {"role": "user", "content": question}
            print('G1 > ', end='', flush=True)
            reply, repeat_next, args.debit_voix = local_response(question, repeat_next, args.debit_voix)
            if reply is None:
                messages, last_documents = prepare_messages(question, history, database, knowledge)
                try:
                    reply = answer(args.url, args.model, messages, args.api)
                except (OSError, ValueError, urllib.error.URLError) as error:
                    print(f'\nErreur de dialogue : {error}', file=sys.stderr)
                    print('Vérifier le serveur de dialogue local et le modèle.', file=sys.stderr)
                    continue
                history.extend([user, {"role": "assistant", "content": reply}])
                if last_documents:
                    print('Références fournies au modèle :\n' + references(last_documents))
            else:
                last_documents = []
                print(reply)
            # Limiter le contexte et conserver des paires question/réponse complètes.
            while len(history) > 6 or sum(len(m['content']) for m in history) > 2400:
                del history[:2]
            if args.voix:
                try:
                    speak(reply, args.volume_voix, args.debit_voix)
                except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                    print('Voix indisponible : ' + str(error), file=sys.stderr)
                    print('La réponse reste disponible dans le terminal.', file=sys.stderr)
        except (EOFError, KeyboardInterrupt):
            print('\nFin du chat.')
            return 0


if __name__ == '__main__':
    sys.exit(main())
