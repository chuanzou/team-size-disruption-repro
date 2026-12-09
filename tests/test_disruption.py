"""Unit tests for the disruption index on a tiny hand-made citation graph.

Graph (arrows point from the citing paper to the cited paper), focal paper F published in 2005:

    R1 (1998), R2 (2001)                      older work
    F  (2005) -> R1, R2                       focal paper
    A  (2006) -> F                            NF
    B  (2007) -> F, R1                        NB
    C  (2008) -> R1                           NR
    D  (2009) -> R1, R2                       NR  (counted once although it cites two references)
    E  (2010) -> F, X                         NF
    G  (2020) -> F                            outside the 10-year window (2005..2015)
    H  (2004) -> R1                           published before F: never counted
    X  (2007) -> (unrelated paper Z)          unrelated

Inside the 10-year window: NF = 2, NB = 1, NR = 2  ->  D = (2 - 1) / (2 + 1 + 2) = 0.2
"""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from disruption import (  # noqa: E402
    DisruptionCounts,
    classify_citer,
    counts_from_api_counts,
    counts_from_graph,
    disruption_index,
    in_window,
    nf_nb_from_citers,
)

GRAPH = {
    "R1": {"year": 1998, "refs": []},
    "R2": {"year": 2001, "refs": ["R1"]},
    "Z": {"year": 1990, "refs": []},
    "F": {"year": 2005, "refs": ["R1", "R2"]},
    "A": {"year": 2006, "refs": ["F"]},
    "B": {"year": 2007, "refs": ["F", "R1"]},
    "C": {"year": 2008, "refs": ["R1"]},
    "D": {"year": 2009, "refs": ["R1", "R2"]},
    "E": {"year": 2010, "refs": ["F", "X"]},
    "G": {"year": 2020, "refs": ["F"]},
    "H": {"year": 2004, "refs": ["R1"]},
    "X": {"year": 2007, "refs": ["Z"]},
}


def test_hand_made_graph_window_10():
    c = counts_from_graph("F", GRAPH, window=10)
    assert (c.nf, c.nb, c.nr) == (2, 1, 2)
    assert c.n_citers == 3
    assert c.d == pytest.approx(0.2)


def test_hand_made_graph_no_window_includes_late_citer_but_not_earlier_paper():
    c = counts_from_graph("F", GRAPH, window=None)
    # G (2020) now counts as NF; H (2004, before the focal paper) still does not count.
    assert (c.nf, c.nb, c.nr) == (3, 1, 2)
    assert c.d == pytest.approx(2 / 6)


def test_shorter_window_changes_counts():
    c = counts_from_graph("F", GRAPH, window=2)  # 2005..2007: A (F), B (B)
    assert (c.nf, c.nb, c.nr) == (1, 1, 0)
    assert c.d == 0.0


def test_purely_disruptive_and_purely_developmental():
    disruptive = {
        "R": {"year": 2000, "refs": []},
        "F": {"year": 2005, "refs": ["R"]},
        "A": {"year": 2006, "refs": ["F"]},
        "B": {"year": 2007, "refs": ["F"]},
    }
    assert counts_from_graph("F", disruptive).d == 1.0
    developmental = {
        "R": {"year": 2000, "refs": []},
        "F": {"year": 2005, "refs": ["R"]},
        "A": {"year": 2006, "refs": ["F", "R"]},
        "B": {"year": 2007, "refs": ["F", "R"]},
    }
    assert counts_from_graph("F", developmental).d == -1.0


def test_nr_dilutes_towards_zero():
    assert disruption_index(5, 0, 0) == 1.0
    assert disruption_index(5, 0, 95) == pytest.approx(0.05)
    assert disruption_index(0, 5, 95) == pytest.approx(-0.05)


def test_zero_denominator_is_nan():
    assert math.isnan(disruption_index(0, 0, 0))
    lonely = {"F": {"year": 2005, "refs": []}}
    assert math.isnan(counts_from_graph("F", lonely).d)


def test_d_is_bounded_and_antisymmetric():
    for nf, nb, nr in [(0, 1, 0), (3, 7, 11), (10, 0, 4), (1, 1, 100)]:
        d = disruption_index(nf, nb, nr)
        assert -1.0 <= d <= 1.0
        assert disruption_index(nb, nf, nr) == pytest.approx(-d)


def test_window_is_inclusive_on_both_ends():
    assert in_window(2005, 2005, 10)
    assert in_window(2015, 2005, 10)
    assert not in_window(2016, 2005, 10)
    assert not in_window(2004, 2005, 10)
    assert not in_window(None, 2005, 10)
    assert in_window(2099, 2005, None)


def test_classify_citer():
    refs = {"R1", "R2"}
    assert classify_citer("F", refs, ["F"]) == "F"
    assert classify_citer("F", refs, ["F", "R2"]) == "B"
    assert classify_citer("F", refs, ["R1", "Q"]) == "R"
    assert classify_citer("F", refs, ["Q"]) is None


def test_nf_nb_from_citers_matches_graph():
    focal = GRAPH["F"]
    citers = [(rec["year"], rec["refs"]) for pid, rec in GRAPH.items() if "F" in rec["refs"]]
    nf, nb = nf_nb_from_citers("F", focal["year"], focal["refs"], citers, window=10)
    full = counts_from_graph("F", GRAPH, window=10)
    assert (nf, nb) == (full.nf, full.nb)


def test_nf_nb_works_with_prefiltered_reference_lists():
    # The pipeline stores, for each citer, only the references that matter (focal ids and focal refs).
    citers = [(2006, {"F"}), (2007, {"F", "R1"}), (2010, {"F"})]
    assert nf_nb_from_citers("F", 2005, ["R1", "R2"], citers) == (2, 1)


def test_api_count_path_equals_graph_path():
    # What a count API would return for the hand-made graph inside the window 2005..2015:
    n_citers = 3  # A, B, E
    n_both = 1  # B
    n_ref_citers_incl_focal = 4  # B, C, D and F itself (F cites R1, R2 and is published in 2005)
    c = counts_from_api_counts(n_citers, n_both, n_ref_citers_incl_focal)
    assert c == counts_from_graph("F", GRAPH, window=10)
    assert c.d == pytest.approx(0.2)


def test_api_count_path_rejects_inconsistent_input():
    with pytest.raises(ValueError):
        counts_from_api_counts(n_citers=2, n_both=3, n_ref_citers_incl_focal=10)
    with pytest.raises(ValueError):
        counts_from_api_counts(n_citers=5, n_both=3, n_ref_citers_incl_focal=3)


def test_negative_counts_rejected():
    with pytest.raises(ValueError):
        DisruptionCounts(nf=-1, nb=0, nr=0)


def test_d_no_r_variant():
    c = DisruptionCounts(nf=3, nb=1, nr=96)
    assert c.d == pytest.approx(0.02)
    assert c.d_no_r == pytest.approx(0.5)


def test_self_reference_in_focal_refs_is_ignored():
    g = {
        "F": {"year": 2005, "refs": ["F", "R"]},  # dirty data: paper lists itself as a reference
        "R": {"year": 2000, "refs": []},
        "A": {"year": 2006, "refs": ["F"]},
    }
    c = counts_from_graph("F", g)
    assert (c.nf, c.nb, c.nr) == (1, 0, 0)


def test_focal_paper_is_not_its_own_citer():
    # dirty data: the focal paper lists itself as a reference and therefore shows up among its citers
    citers = [(2005, {"F", "R1"}, "F"), (2006, {"F"}, "A"), (2007, {"F", "R1"}, "B")]
    assert nf_nb_from_citers("F", 2005, ["R1", "F"], citers) == (1, 1)
    # without ids the function cannot know, and counts the self-record (documented behaviour)
    assert nf_nb_from_citers("F", 2005, ["R1", "F"], [c[:2] for c in citers]) == (1, 2)
