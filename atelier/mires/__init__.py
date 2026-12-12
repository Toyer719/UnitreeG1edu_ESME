"""Les mires ArUco des points à imprimer (vague 7, section 14.3 du plan) : agent ArUco.

Squelette livré par l'agent Contrats ; l'agent ArUco écrit ce paquet. Le format des mires, leurs numéros et leur
géométrie (motif cellule par cellule : atelier.lieu.mires.cellules_marqueur) sont dans atelier.lieu.mires.

Contrat :
  pdf_mires(lieu, salles=None) -> bytes
      le PDF (A4 portrait, une page par mire, à la taille réelle) des mires du lieu (chemin, id ou Lieu), dans
      l'ordre de salles.yaml, le point principal d'abord ; salles : liste d'ids pour n'en garder que certaines.
      ValueError en français si le lieu n'a pas de mire, ou si un id est inconnu ou sans mire. Le contenu d'une
      page : section 14.3. Utilisé par GET /api/lieux/{id}/mires.pdf, …/mires/{salle}.pdf et
      « g1-mire imprimer --lieu L [--salle ID] [--sortie F.pdf] ».
"""

MESSAGE_PAS_ENCORE_FAIT = "Pas encore fait : {quoi} (vague 7, agent ArUco, section 14.3 du plan)."


def pdf_mires(lieu, salles=None):
    """Le PDF des mires d'un lieu (bytes). Squelette : NotImplementedError."""
    raise NotImplementedError(MESSAGE_PAS_ENCORE_FAIT.format(quoi="le PDF des mires"))
