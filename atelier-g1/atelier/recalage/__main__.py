"""g1-recalage (vague 7, section 14.4 du plan) : le nœud ROS 2 « recalage », sur le PC (Python du projet, OpenCV
ArUco) :

  python -m atelier.recalage --lieu L [--etage E] [-- --ros-args -p suivre_pont:=false -p modele:=simulation …]
"""
import argparse
import sys


def analyseur():
    p = argparse.ArgumentParser(
        prog="g1-recalage", description="Le recalage du robot sur les mires ArUco des points (nœud ROS 2 recalage).",
        epilog="Paramètres ROS après « -- --ros-args » : suivre_pont (faux en simulation), modele (robot ou "
               "simulation), automatique, sujet_image, sujet_odom. L'Atelier le lance avec la navigation quand "
               "l'étage a au moins une mire.")
    p.add_argument("--lieu", required=True, help="identifiant ou dossier du lieu")
    p.add_argument("--etage", default=None, help="étage (défaut : celui du point principal)")
    return p


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ros = []
    if "--" in argv:
        i = argv.index("--")
        argv, ros = argv[:i], argv[i + 1:]
    elif "--ros-args" in argv:
        i = argv.index("--ros-args")
        argv, ros = argv[:i], argv[i:]
    args = analyseur().parse_args(argv)
    try:
        from .noeud import main as lancer
    except ImportError as e:
        print(f"g1-recalage : erreur : ROS 2 introuvable ({e}) : source ~/robot-g1/setup/env.sh", file=sys.stderr)
        return 1
    return lancer(["g1-recalage"] + ros, lieu=args.lieu, etage=args.etage)


if __name__ == "__main__":
    sys.exit(main())
