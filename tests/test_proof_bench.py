"""Offline tests for proof_bench.py (no API calls)."""
import proof_bench as pb


def test_parse_judgment_takes_last_valid_block():
    text = (
        "analysis...\n```json\n{\"verdict\": \"maybe\"}\n```\n"
        "revised:\n```json\n{\"checkpoints\": [], \"fatal_issue\": null, "
        "\"verdict\": \"minor_gaps\", \"score\": 7}\n```"
    )
    j = pb.parse_judgment(text)
    assert j["verdict"] == "minor_gaps" and j["score"] == 7


def test_parse_judgment_rejects_missing_or_bad_json():
    assert pb.parse_judgment("no block here") is None
    assert pb.parse_judgment("```json\n{not json}\n```") is None


def test_judge_text_hides_author_and_lists_steps():
    item = {"definitions": "Let X be a space.", "statement": "X is fine.",
            "checkpoints": ["step a", "step b"], "pitfalls": "p"}
    t = pb.judge_text(item, "Proof. Trivial.")
    assert "1. step a" in t and "2. step b" in t
    assert "author withheld" in t and "claude" not in t.lower()


def test_report_aggregates(tmp_path, monkeypatch):
    monkeypatch.setattr(pb, "ITEMS", tmp_path / "items.jsonl")
    monkeypatch.setattr(pb, "SOLUTIONS", tmp_path / "solutions.jsonl")
    monkeypatch.setattr(pb, "JUDGMENTS", tmp_path / "judgments.jsonl")
    monkeypatch.setattr(pb, "REPORT", tmp_path / "report.md")
    pb.append_jsonl(pb.ITEMS, {"id": "a", "source": {"arxiv_v1": "2026-03-01"},
                               "statement": "s", "checkpoints": []})
    pb.append_jsonl(pb.SOLUTIONS, {"id": "a", "model": "m", "sample": 0,
                                   "status": "ok", "cost_usd": 0.5, "text": "p"})
    for r, v in enumerate(["correct", "minor_gaps"]):
        pb.append_jsonl(pb.JUDGMENTS, {"id": "a", "model": "m", "sample": 0,
                                       "judge": "j", "repeat": r, "verdict": v})
    pb.append_jsonl(pb.SOLUTIONS, {"id": "a", "model": "m", "sample": 1,
                                   "status": "truncated", "cost_usd": 0.5})
    out = pb.report()
    # the truncated answer counts as a proof scoring 0
    assert "| m | 2 | 0.44 | " in out and "| 0/2 | 1 | $1.00 | $0.500 |" in out
    assert "identical verdict on 0/1" in out
    assert "| m | - | 0.44 (n=2) |" in out


def test_report_second_judge_section(tmp_path, monkeypatch):
    monkeypatch.setattr(pb, "ITEMS", tmp_path / "items.jsonl")
    monkeypatch.setattr(pb, "SOLUTIONS", tmp_path / "solutions.jsonl")
    monkeypatch.setattr(pb, "JUDGMENTS", tmp_path / "judgments.jsonl")
    monkeypatch.setattr(pb, "REPORT", tmp_path / "report.md")
    for i in "ab":
        pb.append_jsonl(pb.ITEMS, {"id": i, "source": {"arxiv_v1": "2025-09-01"},
                                   "statement": "s", "checkpoints": []})
        pb.append_jsonl(pb.SOLUTIONS, {"id": i, "model": "m", "sample": 0,
                                       "status": "ok", "cost_usd": 0.1, "text": "p"})
        # primary judge: two repeats, both "correct"
        for r in range(2):
            pb.append_jsonl(pb.JUDGMENTS, {"id": i, "model": "m", "sample": 0,
                                           "judge": "big", "repeat": r,
                                           "verdict": "correct", "cost_usd": 0.05})
    # second judge: agrees on a, disagrees on b
    pb.append_jsonl(pb.JUDGMENTS, {"id": "a", "model": "m", "sample": 0, "judge": "small",
                                   "repeat": 0, "verdict": "correct", "cost_usd": 0.01})
    pb.append_jsonl(pb.JUDGMENTS, {"id": "b", "model": "m", "sample": 0, "judge": "small",
                                   "repeat": 0, "verdict": "major_gap", "cost_usd": 0.01})
    out = pb.report()
    # the second judge does not enter the main score
    assert "| m | 2 | 1.00 | 1.00 to 1.00 | 2/2 | 0 |" in out
    assert "## Second judge (small)" in out
    assert "1/2 proofs (50%)" in out
    assert "| b | m | correct, correct | major_gap |" in out
    assert "| m | 1.00 (n=2) | 0.62 (n=2) |" in out
    rows = pb.load_jsonl(tmp_path / "report_second_judge.jsonl")
    assert [r["agree"] for r in rows] == [True, False]


def test_report_larger_cap_section(tmp_path, monkeypatch):
    monkeypatch.setattr(pb, "ITEMS", tmp_path / "items.jsonl")
    monkeypatch.setattr(pb, "SOLUTIONS", tmp_path / "solutions.jsonl")
    monkeypatch.setattr(pb, "JUDGMENTS", tmp_path / "judgments.jsonl")
    monkeypatch.setattr(pb, "REPORT", tmp_path / "report.md")
    pb.append_jsonl(pb.ITEMS, {"id": "a", "source": {"arxiv_v1": "2025-09-01"},
                               "statement": "s", "checkpoints": []})
    # November-style row: no max_tokens field, truncated at the default cap
    pb.append_jsonl(pb.SOLUTIONS, {"id": "a", "model": "m", "sample": 0,
                                   "status": "truncated", "cost_usd": 1.0})
    # re-solved under a larger cap, finished and judged correct
    pb.append_jsonl(pb.SOLUTIONS, {"id": "a", "model": "m", "sample": 0, "status": "ok",
                                   "cost_usd": 2.0, "text": "p", "max_tokens": 128000,
                                   "output_tokens": 90000})
    pb.append_jsonl(pb.JUDGMENTS, {"id": "a", "model": "m", "sample": 0, "judge": "j",
                                   "repeat": 0, "verdict": "correct",
                                   "solver_max_tokens": 128000})
    out = pb.report()
    # the main table still counts the truncated answer at the default cap
    assert "| m | 1 | 0.00 | 0.00 to 0.00 | 0/1 | 1 | $1.00 | $1.000 |" in out
    assert "## Larger output cap for truncated answers" in out
    assert "| a | m | 128k | ok | 90,000 | correct | - | $2.00 |" in out


def test_cap_of_defaults_to_november_cap():
    assert pb.cap_of({}) == pb.DEFAULT_CAP == 64000
    assert pb.cap_of({"max_tokens": 128000}) == 128000
    assert pb.cap_of({"solver_max_tokens": 128000}) == 128000


def test_thinking_kwargs_by_generation():
    import run_eval
    k = run_eval.thinking_kwargs("claude-opus-5-5", "high", 64000)
    assert k == {"thinking": {"type": "adaptive"}, "output_config": {"effort": "high"}}
    k = run_eval.thinking_kwargs("claude-haiku-4-5", "high", 64000)
    assert k == {"thinking": {"type": "enabled", "budget_tokens": 60000}}
    assert "output_config" not in k
    # the API reports the dated id for 4.5 models; pricing must still resolve
    assert run_eval.cost_usd("claude-haiku-4-5-20251001", 1_000_000, 0) == 1.0
    assert run_eval.cost_usd("claude-fable-5-2", 0, 1_000_000) == 40.0


def test_bootstrap_helpers():
    import random
    rng = random.Random(1)
    assert pb.bootstrap_ci([1.0, 1.0, 1.0], rng, b=200) == (1.0, 1.0)
    lo, hi = pb.bootstrap_ci([0.0, 1.0] * 20, rng, b=2000)
    assert 0.3 < lo < 0.5 < hi < 0.7
    lo, hi = pb.paired_bootstrap_ci([0.0] * 20, [1.0] * 20, rng, nb=200)
    assert (lo, hi) == (1.0, 1.0)


def test_report_generation_pairs(tmp_path, monkeypatch):
    monkeypatch.setattr(pb, "ITEMS", tmp_path / "items.jsonl")
    monkeypatch.setattr(pb, "SOLUTIONS", tmp_path / "solutions.jsonl")
    monkeypatch.setattr(pb, "JUDGMENTS", tmp_path / "judgments.jsonl")
    monkeypatch.setattr(pb, "REPORT", tmp_path / "report.md")
    for i in "abcd":
        pb.append_jsonl(pb.ITEMS, {"id": i, "source": {"arxiv_v1": "2025-09-01"},
                                   "statement": "s", "checkpoints": []})
        for m, v in (("claude-opus-5", "wrong"), ("claude-opus-5-5", "correct")):
            pb.append_jsonl(pb.SOLUTIONS, {"id": i, "model": m, "sample": 0, "status": "ok",
                                           "cost_usd": 0.1, "text": "p"})
            pb.append_jsonl(pb.JUDGMENTS, {"id": i, "model": m, "sample": 0, "judge": "j",
                                           "repeat": 0, "verdict": v})
    out = pb.report()
    assert "| claude-opus-5 | claude-opus-5-5 | 4 | +1.00 | +1.00 to +1.00 | yes |" in out
