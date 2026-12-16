"""Commandes de navigation confirmées depuis la page opérateur."""
import hmac
import json
import re
import secrets
import threading
import time
import unicodedata
from pathlib import Path
from urllib.error import URLError
from urllib.request import build_opener, ProxyHandler, Request

DESTINATIONS = {"1": "point 1", "2": "point 2", "3": "point 3", "accueil": "Accueil"}
DEMANDE = re.compile(
    r"(?:(?:bonjour|salut)[,.!]? )?"
    r"(?:(?:je veux aller|je voudrais aller|emmene-moi|emmene moi|"
    r"(?:tu peux|peux-tu|est-ce que tu peux) m'emmener|va|aller|retourne|"
    r"envoie (?:remi|le robot)) (?:au |a |vers (?:le |l'|la )?|a l')?)?"
    r"(?:(?:point (?:numero )?)?([123])|(accueil))"
)


class Navigation:
    def __init__(self, token_file):
        self.token_file = Path(token_file)
        self.lock = threading.Lock()
        self.pending = {}

    def atelier(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = Request("http://127.0.0.1:18084" + path, data,
                          headers={"Content-Type": "application/json"})
        with build_opener(ProxyHandler({})).open(request, timeout=4) as response:
            return json.load(response)

    def session(self):
        state = self.atelier("/api/robot/etat")
        bridge = state.get("pont") or {}
        if (state.get("mode") != "robot" or not state.get("repere") or bridge.get("perime")
                or not bridge.get("mouvement_permis") or bridge.get("verrou")):
            raise ValueError("Atelier doit être en navigation réelle, avec Rémi repéré et prêt.")
        return state.get("lieu"), state.get("etage"), (state.get("reperage") or {}).get("demande")

    def handle(self, question, key, confirmation):
        phrase = unicodedata.normalize("NFKD", question.lower().replace("’", "'"))
        phrase = "".join(c for c in phrase if not unicodedata.combining(c))
        phrase = " ".join(phrase.strip(" .!?").split())
        match = DEMANDE.fullmatch(phrase)
        if not match and not confirmation:
            return None
        try:
            expected = self.token_file.read_text().strip()
        except OSError:
            expected = ""
        if not expected or not isinstance(key, str) or not hmac.compare_digest(key.encode(), expected.encode()):
            return "Ouvre la page opérateur pour commander la navigation.", None
        with self.lock:
            pending = self.pending.pop(confirmation, None) if isinstance(confirmation, str) else None
            now = time.monotonic()
            self.pending = {token: item for token, item in self.pending.items() if item[0] > now}
            try:
                if match:
                    target = match.group(1) or "accueil"
                    session = self.session()
                    token = secrets.token_urlsafe(24)
                    self.pending = {token: (now + 45, target, session, expected)}
                    return f"Tu confirmes le déplacement vers {DESTINATIONS[target]} ? Réponds oui ou non.", token
                if phrase not in ("oui", "je confirme"):
                    return "Déplacement annulé. Indique une destination pour recommencer.", None
                if not pending or pending[0] <= now or pending[3] != expected:
                    return "La confirmation a expiré. Redemande la destination.", None
                _, target, session, _ = pending
                if self.session() != session:
                    return "Le repérage ou le lieu a changé. Redemande la destination.", None
                result = self.atelier("/api/guide/aller", {"cible": target, "retour": False})
                if result.get("avertissement") or not result.get("ecoute"):
                    return result.get("avertissement") or "Le guide est indisponible.", None
                return f"Ordre envoyé à Atelier pour {DESTINATIONS[target]}.", None
            except ValueError as error:
                return str(error), None
            except (URLError, OSError):
                return "Atelier est inaccessible. Vérifie la liaison et regarde son état avant de réessayer.", None
