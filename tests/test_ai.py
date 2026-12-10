"""The AI layer with fake models: no network, no keys, no cost."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from pipeline import ai

NOW = datetime(2026, 12, 14, 4, 40, tzinfo=timezone.utc)  # a Monday
ROOT = Path(__file__).resolve().parents[1]


def news_doc(tab, n=6, prefix=None):
    prefix = prefix or tab
    items = [{"id": f"{prefix}{i}", "title": f"Titular {i} de {tab}", "url": f"https://example.com/{tab}/{i}",
              "source": "Medio", "source_id": "m", "published": "2026-12-14T03:00:00Z", "also": []} for i in range(n)]
    return {"schema_version": "1.0", "tab": tab, "title": tab, "generated": "2026-12-14T04:38:00Z",
            "status": "ok", "sources": [], "highlights": items[:3], "items": items[3:], "summary": None}


class Fake:
    """Answers by matching a word in the prompt. Records every call."""

    def __init__(self, routes, fail=False):
        self.routes, self.fail, self.calls = routes, fail, []

    def __call__(self, url, headers, body):
        self.calls.append((url, headers, body))
        if self.fail:
            raise ai.AIError("HTTP 401: invalid x-api-key")
        prompt = json.dumps(body, ensure_ascii=False)
        answer = next((v for k, v in self.routes.items() if k in prompt), {})
        text = json.dumps(answer(prompt) if callable(answer) else answer, ensure_ascii=False)
        if "anthropic" in url:
            return {"content": [{"type": "text", "text": text}], "usage": {"input_tokens": 1000, "output_tokens": 100}}
        return {"candidates": [{"content": {"parts": [{"text": text}]}}],
                "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 100}}


def providers(claude_routes, gemini_routes, max_calls=50, fail=()):
    budget = ai.Budget(max_calls)
    fc, fg = Fake(claude_routes, "claude" in fail), Fake(gemini_routes, "gemini" in fail)
    c = ai.Provider("claude", "Claude", "claude-haiku-5-5", "k1", budget, 0.1, 0.5, post=fc)
    g = ai.Provider("gemini", "Gemini", "gemini-3.5-flash-lite", "k2", budget, 0.25, 1.5, "low", post=fg)
    return c, g, fc, fg


WRITE = {"lines": [{"text": "Primera idea", "ids": ["adtech0"]}, {"text": "Segunda idea", "ids": ["adtech1"]},
                   {"text": "Tercera idea inventada", "ids": ["adtech2"]}]}
CHECK = {"lines": [{"n": 1, "verdict": "ok", "text": "Primera idea"},
                   {"n": 2, "verdict": "fixed", "text": "Segunda idea, corregida"},
                   {"n": 3, "verdict": "drop", "text": ""}]}


def test_summary_keeps_checked_lines_fixes_and_drops_the_rest():
    c, g, _, _ = providers({"verificador": CHECK}, {"resúmenes": WRITE})
    s = ai.summary(news_doc("adtech"), g, c)
    assert [ln["text"] for ln in s["lines"]] == ["Primera idea", "Segunda idea, corregida"]
    assert [ln["checked"] for ln in s["lines"]] == ["ok", "fixed"]
    assert (s["fixed"], s["dropped"], s["writer"], s["checker"]) == (1, 1, "gemini", "claude")


def test_summary_ids_are_cleaned_but_the_checker_decides():
    odd = {"lines": [{"text": "Algo", "ids": ["no-existe", "[adtech1]"]}]}
    c, g, _, _ = providers({"verificador": {"lines": [{"n": 1, "verdict": "ok"}]}}, {"resúmenes": odd})
    s = ai.summary(news_doc("adtech"), g, c)
    assert s["lines"] == [{"text": "Algo", "ids": ["adtech1"], "checked": "ok"}]


def test_an_answer_without_json_gets_one_more_try():
    answers = iter(["perdón, aquí va", '{"lines": [{"text": "Bien", "ids": []}]}'])
    def post(url, headers, body):
        return {"candidates": [{"content": {"parts": [{"text": next(answers)}]}}], "usageMetadata": {}}
    g = ai.Provider("gemini", "Gemini", "m", "k", ai.Budget(5), post=post)
    assert g.ask_json("s", "u") == {"lines": [{"text": "Bien", "ids": []}]} and g.usage.calls == 2


def test_a_line_the_checker_did_not_review_is_dropped():
    c, g, _, _ = providers({"verificador": {"lines": [{"n": 1, "verdict": "ok"}]}}, {"resúmenes": WRITE})
    s = ai.summary(news_doc("adtech"), g, c)
    assert len(s["lines"]) == 1 and s["dropped"] == 2


def test_consensus_marks_what_both_picked_first():
    c, g, _, _ = providers({"Elige los 3": {"picks": [{"id": "adtech4", "why": "a"}, {"id": "adtech1", "why": "b"},
                                                    {"id": "zzz", "why": "x"}]}},
                           {"Elige los 3": {"picks": [{"id": "adtech1", "why": "c"}, {"id": "adtech5", "why": "d"}]}})
    r = ai.consensus(news_doc("adtech"), [c, g], "alguien")
    assert [p["id"] for p in r["picks"]] == ["adtech1", "adtech4", "adtech5"]
    assert r["picks"][0]["by"] == ["claude", "gemini"] and r["agreed"] == 1
    assert r["picks"][0]["url"] == "https://example.com/adtech/1"


def test_consensus_reads_a_bare_list_of_picks():
    c, g, _, _ = providers({"Elige los 3": {"picks": [{"id": "adtech1", "why": "a"}]}},
                           {"Elige los 3": [{"id": "adtech1", "why": "b"}, {"id": "adtech2", "why": "c"}]})
    r = ai.consensus(news_doc("adtech"), [c, g], "alguien")
    assert r["picks"][0]["by"] == ["claude", "gemini"] and len(r["picks"]) == 2


def test_consensus_needs_both_models():
    c, g, _, _ = providers({"Elige los 3": {"picks": [{"id": "adtech1"}]}}, {}, fail=("gemini",))
    assert ai.consensus(news_doc("adtech"), [c, g], "alguien") is None


def test_versus_asks_both_and_compares():
    c, g, _, _ = providers({"Pregunta": {"points": ["c1", "c2", "c3"]}},
                           {"Comparas": {"agree": "Coinciden en X", "differ": "Difieren en Y"},
                            "Pregunta": {"points": ["g1", "g2"]}})
    v = ai.versus([news_doc("adtech"), news_doc("sdks")], c, g, "¿Qué pasa?", NOW)
    assert v["answers"] == {"claude": ["c1", "c2", "c3"], "gemini": ["g1", "g2"]}
    assert (v["agree"], v["differ"], v["week"]) == ("Coinciden en X", "Difieren en Y", "2026-W51")


def test_versus_runs_on_mondays_or_when_a_week_old():
    week_old = {"generated": "2026-12-07T04:40:00Z"}
    assert ai.versus_due(None, NOW, 7)
    assert ai.versus_due({"generated": "2026-12-12T04:40:00Z"}, NOW, 7)  # Monday
    assert not ai.versus_due({"generated": "2026-12-14T04:00:00Z"}, NOW, 7)  # already today
    tuesday = datetime(2026, 12, 15, 4, 40, tzinfo=timezone.utc)
    assert not ai.versus_due({"generated": "2026-12-14T04:40:00Z"}, tuesday, 7)
    assert ai.versus_due(week_old, datetime(2026, 12, 16, tzinfo=timezone.utc), 7)


def test_framing_finds_a_shared_story_and_both_read_it():
    es, de = news_doc("politica-es", prefix="es"), news_doc("politica-de", prefix="de")
    c, g, _, _ = providers({"editor": {"topic": "Cumbre de la UE", "es_ids": ["es1"], "de_ids": ["de2", "nope"]},
                            "Comparas": {"agree": False, "note": "Difieren en el foco"},
                            "Analizas": {"es": "En España, X", "de": "En Alemania, Y"}},
                           {"Analizas": {"es": "España mira X", "de": "Alemania mira Z"}})
    f = ai.framing(es, de, c, g)
    assert f["topic"] == "Cumbre de la UE"
    assert [i["id"] for i in f["es"]] == ["es1"] and [i["id"] for i in f["de"]] == ["de2"]
    assert f["reads"]["gemini"]["de"] == "Alemania mira Z" and f["agree"] is False


def test_framing_without_a_shared_story_shows_nothing():
    c, g, _, _ = providers({"editor": {"topic": None, "es_ids": [], "de_ids": []}}, {})
    assert ai.framing(news_doc("politica-es"), news_doc("politica-de"), c, g) is None


def test_budget_stops_calls():
    c, g, _, _ = providers({"verificador": CHECK}, {"resúmenes": WRITE}, max_calls=1)
    with pytest.raises(ai.BudgetExceeded):
        ai.summary(news_doc("adtech"), g, c)


def test_json_is_read_even_inside_code_fences_and_broken_json_fails():
    assert ai.parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert ai.parse_json('{"a": 1}\n{"b": 2}') == {"a": 1}
    assert ai.parse_json('[{"id": "x"}, {"id": "y"}]') == {"_list": [{"id": "x"}, {"id": "y"}]}
    assert ai.parse_json('[{"lines": [1]}]') == {"lines": [1]}
    assert ai.parse_json('[{"id": "x"}]') == {"_list": [{"id": "x"}]}
    with pytest.raises(ai.AIError):
        ai.parse_json("no hay json aquí")


def test_texts_are_cut_and_flattened():
    t = ai.clean("una\n<b>frase</b>   larga " * 40, 50)
    assert len(t) <= 50 and "\n" not in t and t.endswith("…")


def _write_out(tmp_path, tabs):
    out = tmp_path / "out"
    out.mkdir()
    for t in tabs:
        (out / f"{t}.json").write_text(json.dumps(news_doc(t)), encoding="utf-8")
    (out / "hoy.json").write_text(json.dumps({"layout": "brief", "tab": "hoy"}), encoding="utf-8")
    return out


def test_enrich_writes_ai_blocks_and_never_touches_other_layouts(tmp_path):
    out = _write_out(tmp_path, ["adtech", "juegos"])
    (tmp_path / "data").mkdir()
    cfg = {"summary": {"tabs": ["adtech", "juegos"], "writer": "gemini", "checker": "claude"},
           "consensus": {"tabs": ["adtech"], "audience": "x"},
           "versus": {"tab": "adtech", "inputs": ["adtech"], "question": "¿Q?"}}
    write = lambda p: {"lines": [{"text": "Idea", "ids": ["adtech0" if "adtech" in p else "juegos0"]}]}
    c, g, _, _ = providers({"verificador": {"lines": [{"n": 1, "verdict": "ok"}]},
                            "Elige los 3": {"picks": [{"id": "adtech0"}]}, "Pregunta": {"points": ["c"]}},
                           {"resúmenes": write, "Elige los 3": {"picks": [{"id": "adtech0"}]},
                            "Comparas": {"agree": "a", "differ": "b"}, "Pregunta": {"points": ["g"]}})
    done = ai.enrich(out, tmp_path, {"claude": c, "gemini": g}, cfg, NOW)
    assert done == {"adtech": ["summary", "consensus", "versus"], "juegos": ["summary"]}
    adtech = json.loads((out / "adtech.json").read_text())
    assert adtech["ai"]["models"] == {"claude": "claude-haiku-5-5", "gemini": "gemini-3.5-flash-lite"}
    assert "ai" not in json.loads((out / "hoy.json").read_text())
    for p in out.glob("*.json"):  # keys never reach a file
        assert "k1" not in p.read_text() and "k2" not in p.read_text()


def test_enrich_keeps_last_weeks_versus_and_drops_yesterdays_summary(tmp_path):
    out = _write_out(tmp_path, ["adtech"])
    doc = json.loads((out / "adtech.json").read_text())
    doc["ai"] = {"summary": {"lines": [{"text": "de ayer"}]}}
    (out / "adtech.json").write_text(json.dumps(doc))
    (tmp_path / "data").mkdir()
    prev = {"generated": "2026-12-14T04:00:00Z", "answers": {"claude": ["c"], "gemini": ["g"]}}
    (tmp_path / "data" / "adtech.json").write_text(json.dumps({"ai": {"versus": prev}}))
    c, g, _, _ = providers({}, {}, fail=("claude", "gemini"))
    ai.enrich(out, tmp_path, {"claude": c, "gemini": g}, {"versus": {"tab": "adtech"},
                                                          "summary": {"tabs": ["adtech"]}}, NOW)
    got = json.loads((out / "adtech.json").read_text())["ai"]
    assert got["versus"] == prev and "summary" not in got


def test_main_without_keys_publishes_without_ai_and_stays_green(tmp_path, capsys):
    out = _write_out(tmp_path, ["adtech"])
    assert ai.main(["--dir", str(out), "--root", str(ROOT)], env={}) == 0
    assert "Falta el secret ANTHROPIC_API_KEY" in capsys.readouterr().out
    assert "ai" not in json.loads((out / "adtech.json").read_text())


def test_main_goes_red_when_a_model_never_answers(tmp_path):
    out = _write_out(tmp_path, ["adtech"])
    env = {"ANTHROPIC_API_KEY": "x", "GEMINI_API_KEY": "y"}
    assert ai.main(["--dir", str(out), "--root", str(ROOT)], env=env, post=Fake({}, fail=True)) == 1


def test_requests_carry_the_key_only_in_headers_and_ask_for_json():
    c, g, fc, fg = providers({"verificador": CHECK}, {"resúmenes": WRITE})
    ai.summary(news_doc("adtech"), g, c)
    url, headers, body = fg.calls[0]
    assert "k2" not in url and headers["x-goog-api-key"] == "k2"
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    url, headers, body = fc.calls[0]
    assert headers["x-api-key"] == "k1" and body["model"] == "claude-haiku-5-5"
    assert "temperature" not in body  # rejected by the newer Claude models


def test_config_names_only_public_news_tabs():
    from pipeline.registry import load_tabs
    tabs = {t["id"]: t for t in load_tabs(ROOT / "tabs.json")}
    cfg = ai.load_config(ROOT)
    named = set(cfg["summary"]["tabs"]) | set(cfg["consensus"]["tabs"]) | set(cfg["versus"]["inputs"])
    named |= {cfg["versus"]["tab"], cfg["framing"]["es"], cfg["framing"]["de"]}
    for t in named:
        assert tabs[t]["visibility"] == "public" and tabs[t]["kind"] == "news"
