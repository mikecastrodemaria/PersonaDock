"""Tests for the panel runner and its exports."""

import json
from unittest.mock import Mock

from conversation.generation import build_chat_options, detect_repetition
from conversation.panel import parse_stimulus, run_panel_for_persona, PanelResult, PANEL_KEY
from conversation.exporter import export_panel_markdown, export_panel_csv, panel_averages
from conversation.manager import ConversationManager
from core.database import Database
from persona.models import Persona

DEBRIEF = {
    "resume": "ok", "comprehension": "ok", "interet": 6, "confiance": 4, "intention": 2,
    "objections": ["Trop cher"], "declencheurs": [], "verbatims": ["C'est cher."],
    "recommandations": ["Baisser le prix"],
}


def _client(reply_tokens=("C'est ", "cher."), debrief=DEBRIEF):
    client = Mock()

    def chat(model, messages, options=None, stream=False, **kw):
        if stream:
            return iter(reply_tokens)
        return json.dumps(debrief)
    client.chat.side_effect = chat
    return client


def _manager(tmp_path, persona):
    db = Database(tmp_path / "t.db"); db.connect()
    db.execute("INSERT INTO personas (id, name, file_path) VALUES (?, ?, ?)",
               (persona.id, persona.name, "x.md"))
    db.commit()
    return ConversationManager(db)


def test_parse_stimulus():
    assert parse_stimulus("Bonjour\nligne 2\n---\n\nRelance\n---\n") == ["Bonjour\nligne 2", "Relance"]
    assert parse_stimulus("  ") == []


def test_build_chat_options_defaults_and_trace():
    opts, trace = build_chat_options({"temperature": 0.5, "_memory": {}}, "m", 3000, "Mike", seed=7)
    assert "_memory" not in opts and opts["seed"] == 7 and opts["num_ctx"] >= 3600
    assert "\nMike:" in opts["stop"]
    assert trace == {"model": "m", "temperature": 0.5, "num_predict": opts["num_predict"],
                     "num_ctx": opts["num_ctx"], "repeat_penalty": opts["repeat_penalty"], "seed": 7}
    assert "seed" not in build_chat_options({}, "m", 3000)[0]


def test_detect_repetition():
    assert detect_repetition("abc " * 400) and not detect_repetition("court")


def test_panel_run_persists_conversation_and_debrief(tmp_path):
    persona = Persona(id="p1", name="Camille", system_prompt="Tu es Camille.")
    cm = _manager(tmp_path, persona)
    client = _client()
    seen = []
    r = run_panel_for_persona(
        persona, ["Offre à 49 €", "Et sans engagement ?"],
        ollama_client=client, conversation_manager=cm, model_name="m",
        panel_label="Test A", panel_id="panel_1", seed=3, available_moods=[],
        on_token=seen.append,
    )
    assert r.error is None and r.replies == ["C'est cher.", "C'est cher."]
    assert r.debrief["intention"] == 2 and r.debrief["verbatims"] == ["C'est cher."]
    assert seen[-1] == "C'est cher."
    msgs = cm.get_messages(r.conversation_id)
    assert [m.role for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert msgs[1].metadata["gen"]["seed"] == 3
    conv = cm.get_conversation(r.conversation_id)
    assert conv.title == "Panel · Test A" and conv.options[PANEL_KEY]["id"] == "panel_1"
    assert conv.options["_debrief"]["interet"] == 6
    # second turn must carry the first exchange as history
    second_call = [c for c in client.chat.call_args_list if c.kwargs.get("stream")][1]
    assert any(m["content"] == "C'est cher." for m in second_call.kwargs["messages"])
    # internal keys never leak into Ollama options
    assert not any(k.startswith("_") for k in second_call.kwargs["options"])


def test_panel_isolates_failures(tmp_path):
    persona = Persona(id="p1", name="Camille", system_prompt="x")
    cm = _manager(tmp_path, persona)
    boom = Mock(); boom.chat.side_effect = RuntimeError("ollama down")
    r = run_panel_for_persona(persona, ["Hi"], ollama_client=boom, conversation_manager=cm,
                              model_name="m", panel_label="L", panel_id="i")
    assert r.error == "ollama down" and r.debrief is None
    bad = _client(debrief="pas du json")
    r2 = run_panel_for_persona(persona, ["Hi"], ollama_client=bad, conversation_manager=cm,
                               model_name="m", panel_label="L", panel_id="i")
    assert r2.error is None and r2.replies and r2.debrief is None and r2.debrief_error


def test_panel_exports():
    results = [
        PanelResult("a", "Camille", "c1", ["C'est cher."], ["irrite"], dict(DEBRIEF)),
        PanelResult("b", "Lukas", "c2", ["Cool."], [None], {**DEBRIEF, "interet": 9, "objections": []}),
        PanelResult("c", "Zoé", None, error="timeout"),
    ]
    assert panel_averages(results) == {"interet": 7.5, "confiance": 4.0, "intention": 2.0}
    md = export_panel_markdown("Test A", ["Offre à 49 €"], results, "m", "big", 3, "Mike")
    assert "| Camille | 6/10 | 4/10 | 2/10 | Trop cher |" in md
    assert "| **Moyenne** | **7.5**" in md and "Échec : timeout" in md and "Seed :** 3" in md
    csv_text = export_panel_csv(results)
    assert csv_text.count("\n") == 4 and "Camille,6,4,2,irrite,Trop cher" in csv_text
