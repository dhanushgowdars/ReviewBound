"""Shared invented data and a controllable stand-in for runner tests."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from experiments.plan import WINDOWS
from experiments.rehearsal import synthetic_data
from experiments.trainers import StandInTrainer


class Fixture(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = TemporaryDirectory()
        cls.addClassCleanup(cls.shared.cleanup)
        cls.data = synthetic_data(Path(cls.shared.name))

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)


class Planted(StandInTrainer):
    """Scores that find planted frauds only when a chosen family is present."""

    def __init__(self, data, helpful):
        self.by_row = dict(zip(map(int, data.table.ids), map(int, data.labels)))
        self.helpful, self.data, self.calls = helpful, data, []

    def fit_predict(self, stage, training, trees, seed, fit, fit_labels, score):
        self.calls.append((stage, training.name, trees, seed))
        days = self.data.table.days
        window = next(w for w in WINDOWS
                      if ((days >= w.score_first) & (days <= w.score_last)).sum() == score.values.shape[0])
        rows = np.flatnonzero((days >= window.score_first) & (days <= window.score_last))
        labels = self.data.labels[rows]
        noise = np.random.default_rng(5).random(len(rows))
        return replace(super().fit_predict(stage, training, trees, seed, fit, fit_labels, score),
                       scores=noise / 10 + (labels * .9 if self.helpful in score.names else 0))
