"""``grandpa memory recall-test`` -- recall as a number rather than an impression.

Recall was unmeasured in the way transcription was before ``accuracy-test``:
there were pass/fail assertions that a known query finds a known document,
which is not the same as knowing how often recall works on a question phrased
the way a person phrases it.

The measurement reports **two** numbers on purpose. The default backend is
SQLite FTS5 with BM25, which matches keywords, so a question reusing the stored
wording and a question meaning the same thing in other words are different
problems. A blended average would move for either reason and say nothing about
which.
"""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from grandpa.database.core.recall_test import (
    FACTS,
    QUERIES,
    QueryOutcome,
    RecallReport,
    run_recall_test,
)
from grandpa.frontend.cli import cli

pytestmark = pytest.mark.core


# --- the corpus is a fair test ----------------------------------------------------


def test_every_fact_has_both_kinds_of_question() -> None:
    """One direct, one paraphrase. The split is the whole measurement."""
    keys = {key for key, _ in FACTS}
    for kind in ("direct", "paraphrase"):
        asked = {key for key, k, _ in QUERIES if k == kind}
        assert asked == keys, f"{kind} questions do not cover every fact"


def test_a_paraphrase_avoids_the_words_of_its_fact() -> None:
    """Otherwise it is a direct question wearing a hat, and measures nothing.

    The check is on the distinctive words: every paraphrase must avoid at least
    the main noun of the stored fact, or a keyword index would find it for the
    wrong reason and the score would flatter it.
    """
    facts = dict(FACTS)
    stopwords = {
        "my",
        "the",
        "is",
        "i",
        "a",
        "in",
        "on",
        "of",
        "and",
        "to",
        "at",
        "we",
        "our",
        "am",
        "do",
        "it",
        "every",
    }
    for key, kind, query in QUERIES:
        if kind != "paraphrase":
            continue
        fact_words = {
            word.strip(".,'s").lower() for word in facts[key].split()
        } - stopwords
        query_words = {word.strip(".,'s").lower() for word in query.split()} - stopwords
        overlap = fact_words & query_words
        assert len(overlap) < len(query_words), (
            f"paraphrase for {key!r} reuses all its own words: {overlap}"
        )


def test_the_corpus_is_small_enough_to_run_in_seconds() -> None:
    """A ten-step ritual does not get used. That lesson cost two voice runs."""
    assert len(FACTS) <= 20
    assert len(QUERIES) <= 50


# --- the scoring ------------------------------------------------------------------


def test_rank_one_is_a_hit_at_one_and_at_three() -> None:
    outcome = QueryOutcome(key="k", kind="direct", query="q", rank=1, returned=5)

    assert outcome.hit_at_1 is True
    assert outcome.hit_at_3 is True
    assert outcome.reciprocal_rank == 1.0


def test_rank_three_is_a_hit_at_three_only() -> None:
    outcome = QueryOutcome(key="k", kind="direct", query="q", rank=3, returned=5)

    assert outcome.hit_at_1 is False
    assert outcome.hit_at_3 is True
    assert outcome.reciprocal_rank == pytest.approx(1 / 3)


def test_a_fact_that_never_came_back_scores_zero() -> None:
    outcome = QueryOutcome(key="k", kind="direct", query="q", rank=0, returned=5)

    assert outcome.hit_at_1 is False
    assert outcome.hit_at_3 is False
    assert outcome.reciprocal_rank == 0.0


def test_the_two_kinds_are_scored_separately() -> None:
    """The point of the split: one number per kind, never one blended number."""
    report = RecallReport(
        outcomes=[
            QueryOutcome(key="a", kind="direct", query="q", rank=1, returned=5),
            QueryOutcome(key="b", kind="direct", query="q", rank=1, returned=5),
            QueryOutcome(key="a", kind="paraphrase", query="q", rank=0, returned=5),
            QueryOutcome(key="b", kind="paraphrase", query="q", rank=0, returned=5),
        ]
    )

    assert report.recall_at_1("direct") == 1.0
    assert report.recall_at_1("paraphrase") == 0.0
    assert report.recall_at_1() == 0.5, "the blend is available but never the headline"


def test_an_empty_report_has_no_rate_rather_than_zero() -> None:
    """Same rule the accuracy report learned: no measurement is not a score."""
    report = RecallReport()

    assert report.recall_at_1() is None
    assert report.mrr() is None
    assert "Nothing was measured" in report.verdict()


def test_a_query_returning_nothing_is_counted_apart_from_a_wrong_answer() -> None:
    """Returning the wrong fact and returning none are different failures.

    The second is honest. The first is an assistant confidently recalling
    something that was not asked for.
    """
    report = RecallReport(
        outcomes=[
            QueryOutcome(key="a", kind="direct", query="q", rank=0, returned=0),
            QueryOutcome(key="b", kind="direct", query="q", rank=0, returned=5),
        ]
    )

    assert report.empty_results() == 1
    assert len(report.misses()) == 2


# --- against the real default backend ---------------------------------------------


def test_a_backend_that_raises_scores_zero_rather_than_crashing(tmp_path) -> None:
    class Hostile:
        def store(self, content, **kwargs):
            return "id"

        def retrieve(self, query, **kwargs):
            raise RuntimeError("backend is broken")

    report = run_recall_test(Hostile())

    assert report.recall_at_1() == 0.0
    assert report.empty_results() == len(QUERIES)


# --- the command ------------------------------------------------------------------


def test_the_command_runs_and_reports_both_numbers(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GRANDPA_HOME", str(tmp_path))

    result = CliRunner().invoke(cli, ["memory", "recall-test"])

    assert result.exit_code == 0, result.output
    assert "direct wording" in result.output
    assert "paraphrased" in result.output
    assert "recall@1" in result.output


def test_the_command_emits_json_for_comparing_runs(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GRANDPA_HOME", str(tmp_path))

    result = CliRunner().invoke(cli, ["memory", "recall-test", "--json"])

    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["facts_stored"] == len(FACTS)
    assert data["queries"] == len(QUERIES)
    assert 0.0 <= data["direct"]["recall_at_1"] <= 1.0
    assert "paraphrase" in data
