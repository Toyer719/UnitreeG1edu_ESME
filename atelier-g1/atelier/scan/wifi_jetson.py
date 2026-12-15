"""Enregistrement embarqué d'un scan commandé depuis REMI."""

import os
from pathlib import Path
import shlex
import subprocess
import tempfile

RACINE_DISTANTE = "/home/unitree/Projets/esme-g1/atelier-g1/scans"
CONTENEUR = "atelier-g1-scan-wifi"
SCRIPT = Path(__file__).with_name("wifi_enregistreur.py")


class ScanWifi:
    def __init__(self, dossier, carte):
        self.dossier = Path(dossier)
        self.carte = carte
        self.distant = f"{RACINE_DISTANTE}/{self.dossier.parent.parent.name}/{self.dossier.name}"
        self.hote = os.environ["G1_JETSON"]
        self.options = ["-F", os.environ["G1_JETSON_SSH_CONFIG"], "-o", "BatchMode=yes",
                        "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=3"]

    def ssh(self, commande, entree=None):
        resultat = subprocess.run(["ssh", *self.options, self.hote, commande],
                                  input=entree, capture_output=True, timeout=30)
        if resultat.returncode:
            raise OSError(resultat.stderr.decode(errors="replace").strip() or "Erreur SSH")
        return resultat.stdout.decode().strip()

    def demarrer(self):
        dossier = shlex.quote(self.distant)
        installation = f"umask 077; mkdir -p -- {shlex.quote(str(Path(self.distant).parent))} && mkdir -- {dossier}"
        verifier = """actif=$(docker ps -q --filter name=^/g1-jetson$) &&
if test -n "$actif"; then echo 'Arrêtez la navigation avant de scanner.' >&2; exit 1; fi"""
        self.ssh(f"{verifier}\n{installation} && cat > {dossier}/enregistreur.py", SCRIPT.read_bytes())
        dds = ('<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="eth0"/>'
               '</Interfaces></General></Domain></CycloneDDS>')
        lancer = [
            "docker", "run", "--rm", "-d", "--init", "--name", CONTENEUR, "--network", "host",
            "--log-driver", "none", "--label", f"atelier.scan={self.distant}",
            "--user", "UID_GID",
            "-e", "ROS_DOMAIN_ID=0", "-e", "ROS_LOCALHOST_ONLY=0", "-e", "RMW_IMPLEMENTATION=rmw_cyclonedds_cpp",
            "-e", f"CYCLONEDDS_URI={dds}", "-e", "ROS_HOME=/scan/ros", "-e", "ROS_LOG_DIR=/scan/ros",
            "--mount", f"type=bind,source={self.distant},target=/scan",
            "--entrypoint", "bash", "g1-jetson:arm64", "-c",
            'source /opt/ros/humble/setup.bash && source /opt/g1/install/local_setup.bash && '
            'exec python3 /scan/enregistreur.py "$@" >> /scan/scan.log 2>&1',
            "scan", f"{self.distant}/{self.carte}",
        ]
        commande = shlex.join(lancer).replace("--user UID_GID", '--user "$(id -u):$(id -g)"')
        self.ssh(commande)

    def etat(self):
        dossier = shlex.quote(self.distant)
        filtre = shlex.quote(f"label=atelier.scan={self.distant}")
        return self.ssh(
            f"actif=$(docker ps -q --filter {filtre}) && "
            f'if test -f {dossier}/etat && {{ test -n "$actif" || '
            f"! grep -qx enregistrement {dossier}/etat; }}; then cat {dossier}/etat; "
            """elif test -z "$actif"; then echo 'echec: conteneur de scan arrêté'; fi"""
        )

    def demander_fin(self):
        dossier = shlex.quote(self.distant)
        self.ssh(f"test -d {dossier} && touch -- {dossier}/fin")

    def recuperer(self):
        # Les images de navigation déjà installées attendent le nom de carte dans
        # /home/unitree. Seul un lien de compatibilité y est créé.
        if self.carte:
            source_carte = shlex.quote(f"{self.distant}/{self.carte}")
            lien_carte = shlex.quote(f"/home/unitree/{self.carte}")
            self.ssh(f"test -f {source_carte} && "
                     f"(test {lien_carte} -ef {source_carte} || ln -sT -- {source_carte} {lien_carte})")
        destination = self.dossier / "enregistrement"
        if (destination / "metadata.yaml").is_file():
            return
        with tempfile.TemporaryDirectory(dir=self.dossier) as temporaire:
            source = f"{self.hote}:{self.distant}/enregistrement"
            subprocess.run(["scp", *self.options, "-r", source, temporaire], check=True, timeout=900)
            copie = Path(temporaire) / "enregistrement"
            if not (copie / "metadata.yaml").is_file():
                raise OSError("Enregistrement embarqué incomplet")
            copie.rename(destination)
