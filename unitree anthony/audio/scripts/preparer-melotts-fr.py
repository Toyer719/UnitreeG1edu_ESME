#!/usr/bin/env python3
"""Charge à la demande les modules linguistiques du clone MeloTTS isolé."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) / 'melo/text'
cleaner = root / 'cleaner.py'
text = cleaner.read_text()
text = text.replace('from . import chinese, japanese, english, chinese_mix, korean, french, spanish',
                    'from importlib import import_module')
start = text.index('language_module_map = ')
end = text.index('\n\ndef clean_text', start)
text = text[:start] + '''language_module_map = {
    'ZH': 'chinese', 'JP': 'japanese', 'EN': 'english',
    'ZH_MIX_EN': 'chinese_mix', 'KR': 'korean', 'FR': 'french',
    'SP': 'spanish', 'ES': 'spanish',
}
''' + text[end:]
text = text.replace('language_module = language_module_map[language]',
                    "language_module = import_module('.' + language_module_map[language], __package__)")
cleaner.write_text(text)
init = root / '__init__.py'
text = init.read_text()
start = text.index('def get_bert(')
text = text[:start] + '''def get_bert(norm_text, word2ph, language, device):
    from importlib import import_module
    modules = {'ZH': 'chinese_bert', 'EN': 'english_bert', 'JP': 'japanese_bert',
               'ZH_MIX_EN': 'chinese_mix', 'FR': 'french_bert',
               'SP': 'spanish_bert', 'ES': 'spanish_bert', 'KR': 'korean'}
    module = import_module('.' + modules[language], __package__)
    return module.get_bert_feature(norm_text, word2ph, device)
'''
init.write_text(text)
for filename in ('french.py', 'french_bert.py'):
    path = root / filename
    text = path.read_text()
    if 'import os\n' not in text:
        text = 'import os\n' + text
    text = text.replace("model_id = 'dbmdz/bert-base-french-europeana-cased'",
                        "model_id = os.environ.get('REMI_MELO_BERT', 'dbmdz/bert-base-french-europeana-cased')")
    path.write_text(text)
print('Imports linguistiques paresseux et chemin BERT local ; calcul français inchangé.')
