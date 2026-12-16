#!/usr/bin/env python3
"""Lance le serveur Pocket avec un nombre de threads PyTorch explicite.

Pocket 4.0.1 fixe ce nombre à 1 lors de son import, ce qui prend le pas
sur OMP_NUM_THREADS. Ne modifie ni le paquet installé ni ses poids.
"""
import os

from pocket_tts.main import cli_app
import torch


if __name__ == '__main__':
    threads = int(os.environ.get('REMI_POCKET_THREADS', '4'))
    if not 1 <= threads <= 8:
        raise ValueError('REMI_POCKET_THREADS doit être compris entre 1 et 8.')
    torch.set_num_threads(threads)
    print('Pocket : %d threads PyTorch, CPU.' % torch.get_num_threads(), flush=True)
    cli_app()
