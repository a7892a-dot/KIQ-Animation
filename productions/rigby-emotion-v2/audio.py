"""Reuse the KIQ score and rebuild Foley from the new Rigby foot-plant times."""

import importlib.util
from pathlib import Path


HERE = Path(__file__).resolve().parent
source = HERE.parent / 'rigby-gym-run' / 'audio.py'
spec = importlib.util.spec_from_file_location('kiq_score', source)
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)
score.HERE = HERE
score.mix_track()
