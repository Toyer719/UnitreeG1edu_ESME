"""Recherche documentaire locale légère : aucun service ni modèle d'embedding."""
from collections import Counter
from datetime import date
import json
import math
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlparse

STOP = set('a au aux avec ce ces cette dans de des du elle en et est il ils je la le les leur lui ma mais me mes moi mon ne nos notre nous on ou par pas pour qu que quelle quelles quel quels qui sa se ses si son sur ta te tes toi ton tu un une vos votre vous esme sudria ecole bonjour salut merci peux peut voudrais savoir explique parle donner informations information dit dis ca cela combien comment pourquoi'.split())
STOP.update('apres avant donc faire fait faut veux aimerais puis plus ai as avez avezvous propose proposes proposez proposer proposee proposees veut souhaite souhaites souhaiter sont serait etre tres bien pouvoir quelles sont y il'.split())
STOP.update({'etudier', 'etudiants', 'etudiant'})
ALIASES = {
    'cout': 'tarif', 'coute': 'tarif', 'couter': 'tarif', 'prix': 'tarif',
    'frais': 'tarif', 'tarifs': 'tarif', 'payer': 'tarif', 'cher': 'tarif',
    'boursier': 'bourse', 'bourses': 'bourse',
    'candidater': 'admission', 'candidature': 'admission', 'inscrire': 'admission',
    'inscription': 'admission', 'admissions': 'admission',
    'ingenieure': 'ingenieur', 'ingenieurs': 'ingenieur', 'inge': 'ingenieur',
    'preparatoire': 'prepa', 'prepas': 'prepa',
    'specialites': 'majeure', 'specialite': 'majeure', 'majeures': 'majeure',
    'alternant': 'apprentissage', 'alternance': 'apprentissage', 'apprenti': 'apprentissage',
    'bachelors': 'bachelor', 'masters': 'master', 'master': 'msc',
    'coutent': 'tarif', 'telephone': 'contact', 'tel': 'contact',
    'adresses': 'adresse', 'habiter': 'logement', 'loger': 'logement',
    'etranger': 'international', 'internationales': 'international',
    'integrer': 'admission', 'rejoindre': 'admission', 'gagne': 'salaire',
    'gagner': 'salaire', 'dure': 'duree',
    'internationaux': 'international', 'partir': 'mobilite',
    'cree': 'creation', 'creer': 'creation', 'creee': 'creation',
    'robots': 'robotique', 'robot': 'robotique',
    'coder': 'programmation', 'code': 'programmation', 'programmer': 'programmation',
    'cyber': 'cybersecurite', 'hacker': 'cybersecurite', 'hacking': 'cybersecurite',
    'ecolo': 'ecologie', 'ecologique': 'ecologie', 'eoliennes': 'eolien',
    'planete': 'ecologie', 'environnemental': 'ecologie',
    'aerospatial': 'aeronautique', 'avions': 'avion', 'matieres': 'cours',
    'majeurs': 'majeure', 'majeur': 'majeure', 'specialisation': 'majeure',
    'cdi': 'emploi', 'embauche': 'emploi', 'employabilite': 'emploi',
    'prof': 'enseignant', 'profs': 'enseignant', 'professeur': 'enseignant',
    'professeurs': 'enseignant',
}


def folded(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.casefold())
                   if unicodedata.category(c) != 'Mn')


def interests(words):
    """Cibler les spécialités évoquées plutôt que tout le catalogue."""
    groups = {
        'mecatronique': {'robotique', 'mecatronique', 'bricoler', 'mecanique', 'automatisation'},
        'ia': {'ia', 'artificielle', 'intelligence', 'llm', 'pytorch', 'algorithme'},
        'cyber': {'cybersecurite', 'pentest', 'pirate', 'cryptographie'},
        'smartgrids': {'renouvelable', 'ecologie', 'environnement', 'climat', 'solaire', 'eolien', 'grid'},
        'conversion': {'conversion', 'puissance', 'convertisseur', 'nucleaire'},
        'transition': {'transition', 'energetique', 'batiment'},
        'power': {'power', 'renewable', 'simulink'},
        'embarques': {'embarque', 'microcontroleur', 'firmware', 'fpga'},
        'avionique': {'avionique', 'aeronautique', 'avion', 'drone', 'spatial'},
        'mobilite': {'voiture', 'automobile', 'vehicule', 'mobilite', 'lidar', 'adas'},
        'designer': {'designer', 'design', 'dessin', 'creativite', '3d', 'ergonomie'},
        'digital': {'transformation', 'virtualisation'},
        'iot': {'iot', 'lora', 'antenne', 'radio'},
        'biomecanique': {'biomecanique', 'prothese', 'exosquelette', 'anatomie'},
        'biotech': {'biotech', 'biologie', 'imagerie', 'patient', 'vr'},
        'finance': {'finance', 'financier', 'banque', 'assurance', 'stochastique'},
        'bigdata': {'marketing', 'business', 'recommandation'}, 'si': {'si'},
    }
    result = {'majeure-' + topic for topic, keys in groups.items() if words & keys}
    if words & {'sante', 'medical', 'medecine'}:
        result.update({'majeure-biomecanique', 'majeure-biotech'})
        result.discard('majeure-mecatronique')
    if 'energie' in words and not result:
        result.update({'majeure-smartgrids', 'majeure-conversion', 'majeure-transition'})
    if 'data' in words and not result:
        result.update({'majeure-bigdata', 'majeure-ia'})
    if 'mathematique' in words and not result:
        result.update({'majeure-ia', 'majeure-finance'})
    if {'information', 'systeme'} <= words:
        result.add('majeure-si')
    return result


def intents(words, question):
    groups = {
        'fees': {'tarif', 'financement', 'boursier', 'payer', 'gratuit', 'cout', 'cher'},
        'admission': {'admission', 'parcoursup', 'concours', 'inscrire', 'entrer', 'candidature'},
        'contact': {'adresse', 'telephone', 'contact', 'joindre', 'rdv', 'rendezvous'},
        'events': {'agenda', 'horaire', 'date', 'prochaine', 'evenement', 'visite', 'immersion'},
        'salary': {'salaire', 'remuneration', 'paie', 'revenu'},
        'history': {'histoire', 'fondateur', 'fondation', 'creation', 'anciennete'},
        'diploma': {'diplome', 'cti', 'reconnu', 'reconnaissance', 'accreditation'},
        'housing': {'logement', 'restauration', 'loger', 'habiter'},
        'accessibility': {'handicap', 'sport', 'amenagement', 'accessibilite'},
        'international': {'international', 'mobilite', 'erasmus', 'pays', 'etranger'},
        'life': {'vie', 'ambiance', 'association', 'bde', 'soiree', 'club', 'sport'},
        'apprenticeship': {'alternance', 'apprentissage', 'apprenti'},
        'campus': {'campus', 'paris', 'ivry', 'lyon', 'lille', 'bordeaux'},
        'bachelor': {'bachelor'}, 'msc': {'msc'}, 'group': {'ionis', 'rattachement'},
    }
    result = {key for key, values in groups.items() if words & values}
    plain = folded(question)
    if re.search(r'\b(combien de|nombre de|nombre total de|total de) majeures?\b', plain):
        result.add('count')
    if re.search(r'\bquel groupe\b', plain):
        result.add('group')
    if 'groupe' in words and not words & {'projet', 'equipe', 'travail'}:
        result.add('group')
    if 'bourse' in words and not words & {'finance', 'financier', 'banque'}:
        result.add('fees')
    return result


def tokens(text):
    text = ''.join(c for c in unicodedata.normalize('NFD', text.casefold())
                   if unicodedata.category(c) != 'Mn')
    text = re.sub(r'bac\s*\+\s*(\d)', r'bacplus\1', text)
    result = []
    for word in re.findall(r'[a-z0-9]+', text):
        if word in STOP or len(word) < 2:
            continue
        word = ALIASES.get(word, word)
        if word.endswith('s') and len(word) > 4 and word not in {'paris', 'anglais', 'francais', 'ionis'}:
            word = word[:-1]
        result.append(ALIASES.get(word, word))
    return result


class KnowledgeBase:
    def __init__(self, path):
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        if data.get('schema_version') != 1:
            raise ValueError('Version de base documentaire non reconnue.')
        self.collected_at = data['collected_at']
        date.fromisoformat(self.collected_at)
        self.documents = data['documents']
        ids = set()
        self.counts = []
        frequency = Counter()
        for doc in self.documents:
            if doc['id'] in ids:
                raise ValueError('Identifiant documentaire dupliqué.')
            ids.add(doc['id'])
            for url in [doc['url']] + doc.get('also_sources', []):
                if urlparse(url).hostname not in {'esme.fr', 'www.esme.fr'}:
                    raise ValueError('Source hors du site officiel ESME.')
            date.fromisoformat(doc['checked_at'])
            words = tokens(doc['title'] + ' ' + doc['title'] + ' ' +
                           ' '.join(doc['keywords'] * 2) + ' ' + doc['text'])
            count = Counter(words)
            self.counts.append(count)
            frequency.update(count.keys())
        size = len(self.documents)
        self.idf = {word: math.log(1 + (size - number + .5) / (number + .5))
                    for word, number in frequency.items()}
        self.average_length = sum(sum(c.values()) for c in self.counts) / max(size, 1)

    def search(self, question, history=(), limit=4):
        current = set(tokens(question))
        previous = next((m['content'] for m in reversed(history) if m['role'] == 'user'), '')
        followup = bool(re.match(r"^(et\b|pour\b|à\s|a\s|combien\b|ça\b|cela\b|ce\b|cette\b)", question.strip(), re.I))
        followup = followup or bool(current & {'cours', 'projet', 'debouche', 'concretement', 'exemple', 'competence'})
        inherit = previous and not interests(current) and current and len(current) <= 5 and followup
        contextual = current | (set(tokens(previous)) if inherit else set())
        preferred = interests(contextual)
        requested = intents(contextual, question)
        # Une question générale de cursus n'a que des mots très fréquents ;
        # le seuil lexical peut sinon supprimer toutes les fiches pertinentes.
        overview_words = {'formation', 'programme', 'cursus', 'cursu', 'offre', 'etude', 'disponible'}
        if (not inherit and not preferred and current and current <= overview_words
                and current & {'formation', 'programme', 'cursus', 'cursu', 'etude'}):
            by_id = {doc['id']: doc for doc in self.documents}
            return [by_id[key] for key in ('ecole', 'ingenieur', 'majeures') if key in by_id][:limit]
        school = bool(re.search(r'\besme\b|ecole|cours|formation|majeure|venir|choisir', folded(question)))
        motivation = school and bool(re.search(r'\b(bien|bon|bonne|qualite|avis|envie|motiver|motivation|choisir|interessant|interessante|pourquoi|vaut)\b', folded(question)))
        programs = current & {'ingenieur', 'prepa', 'bachelor', 'msc'}
        if not programs:
            programs = contextual & {'ingenieur', 'prepa', 'bachelor', 'msc'}
        if not programs and 'cpge' in current:
            programs = {'ingenieur'}
        cities = current & {'paris', 'ivry', 'bordeaux', 'lille', 'lyon'}
        if not cities:
            cities = contextual & {'paris', 'ivry', 'bordeaux', 'lille', 'lyon'}
        if 'ivry' in cities:
            cities.add('paris')
        ranked = []
        for doc, count in zip(self.documents, self.counts):
            if doc.get('intent') and doc['intent'] not in requested:
                continue
            if doc.get('category') == 'major' and preferred and doc['id'] not in preferred:
                continue
            if doc.get('category') == 'major' and requested & {'fees', 'contact', 'events', 'salary', 'history'}:
                continue
            if cities and doc.get('campus') and doc['campus'] not in cities:
                continue
            if programs and doc.get('programs') and not programs.intersection(doc['programs']):
                continue
            length = sum(count.values())
            score = sum(self.idf.get(word, 0) * count[word] * 2.2 /
                        (count[word] + 1.2 * (.25 + .75 * length / self.average_length))
                        for word in contextual if count[word])
            # Les termes du message présent priment sur un ancien campus ou cursus.
            score += sum(self.idf.get(word, 0) for word in current & set(tokens(doc['title'])))
            if doc['id'] in preferred:
                score += 14
            if motivation and doc['id'] in {'pedagogie', 'fablab', 'ingenieur'}:
                score += 5 if not preferred else 2
            if doc.get('intent') in requested:
                score += 4
            if doc['id'] == 'majeures' and 'majeure' in current and not preferred:
                score += 12
            if doc['id'] == 'metiers' and current & {'emploi', 'carriere', 'debouche'}:
                score += 12
            overview = {'msc': 'msc', 'bachelor': 'bachelors', 'ingenieur': 'ingenieur', 'prepa': 'prepa'}
            if len(current) <= 2 and any(p in current and doc['id'] == item for p, item in overview.items()):
                score += 6
            if score > 0:
                ranked.append((score, doc))
        if not ranked:
            if re.search(r'\besme\b|\bl[’\']école\b', question, re.I):
                return [self.documents[0]]
            return []
        ranked.sort(key=lambda row: row[0], reverse=True)
        threshold = max(2.0, ranked[0][0] * .40)
        return [doc for score, doc in ranked if score >= threshold][:limit]

    def context(self, documents, max_chars=3600):
        blocks = []
        size = 0
        for doc in documents:
            block = (f"[{doc['id']}] {doc['title']}\n"
                     f"Source : {doc['url']} ; consultée le {doc['checked_at']}.\n"
                     + (f"Période : {doc['valid_for']}.\n" if doc.get('valid_for') else '')
                     + doc['text'])
            if size + len(block) + 2 > max_chars:
                continue  # Ne jamais tronquer le montant de frais ou sa réserve de validité.
            blocks.append(block)
            size += len(block) + 2
        return '\n\n'.join(blocks)


def references(documents):
    seen = set()
    result = []
    for doc in documents:
        for url in [doc['url']] + doc.get('also_sources', []):
            if url not in seen:
                result.append(f"- {url} (consulté le {doc['checked_at']})")
                seen.add(url)
    return '\n'.join(result)
