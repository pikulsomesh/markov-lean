"""Build the search's area prior from a saved Markov state model.

``markov-lean pilot`` saves the model under ``<out>/msm``; this module turns
that directory into the ``prior(state_text, candidates)`` callable that
``markov_lean.search`` takes.  In ``configs/search.yaml``::

    prior:
      factory: markov_lean.prior_loader:build_area_prior
      kwargs: {msm_dir: results/pilot2/msm, lam: 0.3}

Files read from ``msm_dir`` (written by ``MSMResult.save``):

* ``featurizer.pkl``: the fitted featurizer, so a new goal state lands in the
  same feature space the microstates were clustered in
* ``centers.npy``: k-means microstate centers, ``(n_micro, d)``
* ``memberships.npy``: PCCA+ memberships, ``(n_micro, n_macro)``, with NaN
  rows for microstates outside the connected set (read as "no information")
* ``coarse_T.npy``: coarse-grained transition matrix, ``(n_macro, n_macro)``

``featurizer.pkl`` is a pickle, and loading a pickle runs code from the file.
Load only a model directory you produced yourself.
"""

from __future__ import annotations

import json
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from .area_prior import AreaPrior, make_prior

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = ("featurizer.pkl", "centers.npy", "memberships.npy")


@dataclass
class MSMArtifacts:
    featurizer: Any
    centers: np.ndarray
    memberships: np.ndarray
    coarse_T: np.ndarray | None
    report: dict


def _resolve(msm_dir: str | Path) -> Path:
    """Relative paths are tried from the working directory first, then from the repo root."""
    p = Path(msm_dir).expanduser()
    if p.is_absolute():
        return p
    here = Path.cwd() / p
    return here if here.exists() or not (ROOT / p).exists() else ROOT / p


def load_msm_artifacts(msm_dir: str | Path) -> MSMArtifacts:
    """Read what the area prior needs from a saved model directory, checking shapes agree."""
    d = _resolve(msm_dir)
    if not d.is_dir():
        raise FileNotFoundError(f"model folder {d} not found; pass the `msm/` folder of a pilot or full run")
    missing = [f for f in REQUIRED if not (d / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"{d} is missing {missing}. Rerun `markov-lean pilot` with the current code; "
            "older runs did not save the featurizer, centers and memberships.")
    with open(d / "featurizer.pkl", "rb") as f:
        featurizer = pickle.load(f)  # noqa: S301 - a file this project wrote; see module docstring
    centers = np.load(d / "centers.npy")
    memberships = np.load(d / "memberships.npy")
    coarse_T = np.load(d / "coarse_T.npy") if (d / "coarse_T.npy").exists() else None
    report = json.loads((d / "msm_report.json").read_text()) if (d / "msm_report.json").exists() else {}
    if centers.shape[0] != memberships.shape[0]:
        raise ValueError(f"centers has {centers.shape[0]} microstates, memberships {memberships.shape[0]}")
    if coarse_T is not None and coarse_T.shape != (memberships.shape[1],) * 2:
        raise ValueError(f"coarse_T is {coarse_T.shape}, expected {(memberships.shape[1],) * 2}")
    probe = np.asarray(featurizer.transform(["⊢ True"]))
    if probe.shape[1] != centers.shape[1]:
        raise ValueError(f"featurizer gives {probe.shape[1]} dims, centers have {centers.shape[1]}")
    return MSMArtifacts(featurizer, centers, memberships, coarse_T, report)


def build_area_prior(msm_dir: str | Path, lam: float = 0.3, use_coarse_T: bool = True,
                     **kwargs: Any) -> AreaPrior:
    """The ``prior(state_text, candidates)`` for ``markov_lean.search``, from a saved model.

    ``lam`` mixes the area scores into the LM's distribution (0 is LM-only).
    ``use_coarse_T`` steers toward the areas the model expects next; without it
    the target is flat and only the diversity and stuck-escape terms act.
    Other keyword arguments go to ``AreaPrior`` (``temperature``, ``k``,
    ``diversity_alpha``, ``window``, ``threshold``, ``escape_strength``).
    """
    art = load_msm_artifacts(msm_dir)
    coarse_T = art.coarse_T if use_coarse_T else None
    return make_prior(art.featurizer, art.centers, art.memberships, lam=lam, coarse_T=coarse_T, **kwargs)


def build_classifier_prior(model_dir: str | Path = "results/pilot3/classifier_prior", lam: float = 0.3,
                           use_T: bool = True, diversity_alpha: float = 0.0, escape_strength: float = 0.0,
                           **kwargs: Any) -> AreaPrior:
    """The same ``prior(state_text, candidates)`` as :func:`build_area_prior`, with areas from the judges.

    ``area_of`` is the class distribution of the classifier that ``python -m markov_lean.classifier_prior
    train`` fitted on the judges' consensus step labels, and the target moves one step by the transition
    matrix counted from consecutive labelled steps (``use_T``; without it the target is flat). The
    defaults match the ``area_l0.3`` condition (``lam`` 0.3, no visit or stall term), so the only change
    is where the areas come from. ``model_dir`` is the training output folder (or the ``.pkl`` itself);
    it is a pickle, so load only one you trained. Other keyword arguments go to ``AreaPrior``.
    """
    from .classifier_prior import load_artifact, make_classifier_prior

    return make_classifier_prior(load_artifact(model_dir), lam=lam, use_T=use_T,
                                 diversity_alpha=diversity_alpha, escape_strength=escape_strength, **kwargs)
