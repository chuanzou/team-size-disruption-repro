"""Disruption index D (Funk & Owen-Smith 2017; Wu, Wang & Evans 2019).

For a focal paper with reference list R, look at the later papers ("the window") and split them:

    NF  cite the focal paper and none of its references
    NB  cite the focal paper and at least one of its references
    NR  cite at least one of its references but not the focal paper

    D = (NF - NB) / (NF + NB + NR)          range [-1, 1]

D near +1: later work cites the focal paper *instead of* its references (disruptive).
D near -1: later work cites the focal paper *together with* its references (developmental).

Two ways to get the three counts are implemented and tested against each other:

* ``counts_from_graph``      - everything computed locally from a citation graph (used in the tests
                               and for NF / NB in the real pipeline);
* ``counts_from_api_counts`` - from three set sizes that a bibliographic API can return directly
                               (used for NR, and for very highly cited papers).

This module has no third-party dependencies.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Mapping, Optional, Set, Tuple

DEFAULT_WINDOW = 10  # years after publication, inclusive: citing year in [t, t + 10]


@dataclass(frozen=True)
class DisruptionCounts:
    nf: int
    nb: int
    nr: int

    def __post_init__(self):
        for name in ("nf", "nb", "nr"):
            v = getattr(self, name)
            if v < 0:
                raise ValueError(f"{name} must be >= 0, got {v}")

    @property
    def n_citers(self) -> int:
        """Papers in the window that cite the focal paper (NF + NB)."""
        return self.nf + self.nb

    @property
    def d(self) -> float:
        return disruption_index(self.nf, self.nb, self.nr)

    @property
    def d_no_r(self) -> float:
        """Variant without the NR term: (NF - NB) / (NF + NB). Used only as a robustness check."""
        return disruption_index(self.nf, self.nb, 0)


def disruption_index(nf: int, nb: int, nr: int) -> float:
    """D = (NF - NB) / (NF + NB + NR). Returns NaN when the denominator is zero."""
    denom = nf + nb + nr
    if denom == 0:
        return math.nan
    return (nf - nb) / denom


def in_window(citing_year: Optional[int], focal_year: int, window: Optional[int] = DEFAULT_WINDOW) -> bool:
    """True if a citing paper published in ``citing_year`` falls in the citation window.

    The window is [focal_year, focal_year + window], both ends inclusive (year resolution).
    ``window=None`` means "everything from the focal year on". Papers without a year are dropped.
    """
    if citing_year is None:
        return False
    if citing_year < focal_year:
        return False
    if window is None:
        return True
    return citing_year <= focal_year + window


def classify_citer(focal_id: str, focal_refs: Set[str], citer_refs: Iterable[str]) -> Optional[str]:
    """Classify one later paper relative to the focal paper: 'F', 'B', 'R' or None (unrelated)."""
    refs = citer_refs if isinstance(citer_refs, (set, frozenset)) else set(citer_refs)
    cites_focal = focal_id in refs
    cites_ref = not focal_refs.isdisjoint(refs)
    if cites_focal and cites_ref:
        return "B"
    if cites_focal:
        return "F"
    if cites_ref:
        return "R"
    return None


def nf_nb_from_citers(
    focal_id: str,
    focal_year: int,
    focal_refs: Iterable[str],
    citers: Iterable[tuple],
    window: Optional[int] = DEFAULT_WINDOW,
) -> Tuple[int, int]:
    """Count NF and NB from the papers that cite the focal paper.

    ``citers`` yields ``(publication_year, referenced_ids)`` or ``(publication_year, referenced_ids,
    citer_id)`` for papers that cite the focal paper. When the id is given, a record of the focal paper
    itself (dirty data: a paper listing itself as a reference) is skipped. The reference lists only need
    to contain the focal paper's own references to be classified correctly, so a pre-filtered
    ("relevant references only") list is fine.
    """
    refs = set(focal_refs)
    refs.discard(focal_id)
    nf = nb = 0
    for item in citers:
        year, citer_refs = item[0], item[1]
        if len(item) > 2 and item[2] == focal_id:
            continue
        if not in_window(year, focal_year, window):
            continue
        if refs.isdisjoint(citer_refs):
            nf += 1
        else:
            nb += 1
    return nf, nb


def counts_from_graph(
    focal_id: str,
    graph: Mapping[str, Mapping[str, object]],
    window: Optional[int] = DEFAULT_WINDOW,
) -> DisruptionCounts:
    """Compute NF, NB, NR for ``focal_id`` from a complete citation graph.

    ``graph`` maps paper id -> {"year": int, "refs": iterable of paper ids}.
    """
    focal = graph[focal_id]
    focal_year = int(focal["year"])
    focal_refs = set(focal["refs"])
    focal_refs.discard(focal_id)
    nf = nb = nr = 0
    for pid, rec in graph.items():
        if pid == focal_id:
            continue
        if not in_window(rec.get("year"), focal_year, window):
            continue
        kind = classify_citer(focal_id, focal_refs, rec["refs"])
        if kind == "F":
            nf += 1
        elif kind == "B":
            nb += 1
        elif kind == "R":
            nr += 1
    return DisruptionCounts(nf, nb, nr)


def counts_from_api_counts(n_citers: int, n_both: int, n_ref_citers_incl_focal: int) -> DisruptionCounts:
    """Turn three set sizes into NF, NB, NR.

    n_citers                 |{works in window citing the focal paper}|
    n_both                   |{works in window citing the focal paper AND >= 1 of its references}|
    n_ref_citers_incl_focal  |{works in window citing >= 1 of its references}|, a set that contains the
                             focal paper itself (it cites its own references and is published in the
                             first year of its own window), hence the "- 1" below.
    """
    if n_both > n_citers:
        raise ValueError(f"n_both ({n_both}) cannot exceed n_citers ({n_citers})")
    nr = n_ref_citers_incl_focal - 1 - n_both
    if nr < 0:
        raise ValueError(
            f"inconsistent counts: n_ref_citers_incl_focal={n_ref_citers_incl_focal}, n_both={n_both}"
        )
    return DisruptionCounts(nf=n_citers - n_both, nb=n_both, nr=nr)
