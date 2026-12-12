"""g1-recalage (vague 7, section 14.4 du plan) : squelette, écrit par l'agent Recalage."""
import sys

from . import MESSAGE_PAS_ENCORE_FAIT

if __name__ == "__main__":
    print(MESSAGE_PAS_ENCORE_FAIT.format(quoi="le nœud recalage (g1-recalage)"), file=sys.stderr)
    sys.exit(1)
