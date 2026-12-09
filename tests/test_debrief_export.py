"""Tests for the out-of-character debrief and conversation export."""

import json
import pytest
from unittest.mock import Mock

from conversation.debrief import (
    DEBRIEF_SCHEMA, build_transcript, build_debrief_messages, normalize_debrief,
    run_debrief, get_debrief, set_debrief,
)
from conversation.exporter import export_markdown, export_csv, safe_filename
from conversation.memory_manager import get_inference_only_options
from conversation.models import Message

MSGS = [
    {"role": "user", "content": "On propose un box de stockage à 5 min de chez vous."},
    {"role": "assistant", "content": '*Elle lève un sourcil.* "Cinq minutes, vraiment ? Et le prix ?"'},
    {"role": "user", "content": "49 € par mois, sans engagement."},
    {"role": "assistant", "content": '"Ok, sans engagement ça m\'intéresse."'},
]

RAW = {
    "resume": "Échange court.", "comprehension": "Box proche.",
    "interet": 7, "confiance": "5", "intention": 14,
    "objections": ["Le prix"], "declencheurs": "Sans engagement",
    "verbatims": ["Cinq minutes, vraiment ? Et le prix ?", "J'adore ce produit"],
    "recommandations": [],
}


def test_transcript_keeps_newest_within_budget():
    t = build_transcript(MSGS, "Mike", "Camille", max_chars=120)
    assert t.startswith("[… début")
    assert t.endswith("ça m'intéresse.\"")


def test_prompt_is_out_of_character_and_contains_transcript():
    prompt = build_debrief_messages("Camille", "Fiche", MSGS, "Mike")
    assert "hors" in prompt[0]["content"]
    assert "Mike : 49 €" in prompt[1]["content"] and "Fiche" in prompt[1]["content"]


def test_normalize_clamps_scores_and_checks_verbatims():
    d = normalize_debrief(RAW, MSGS)
    assert (d["interet"], d["confiance"], d["intention"]) == (7, 5, 10)
    assert d["declencheurs"] == ["Sans engagement"]
    assert d["verbatims"] == ["Cinq minutes, vraiment ? Et le prix ?"]
    assert d["verbatims_non_verifies"] == ["J'adore ce produit"]


def test_run_debrief_uses_schema_and_parses_fenced_json():
    client = Mock()
    client.chat.return_value = "```json\n" + json.dumps(RAW) + "\n```"
    d = run_debrief(client, "m", "Camille", "Fiche", MSGS, "Mike")
    kwargs = client.chat.call_args.kwargs
    assert kwargs["response_format"] == DEBRIEF_SCHEMA and kwargs["stream"] is False
    assert kwargs["options"]["num_ctx"] >= 4096
    assert d["model"] == "m" and d["message_count"] == 4


def test_run_debrief_rejects_empty_or_garbage():
    with pytest.raises(ValueError):
        run_debrief(Mock(), "m", "C", "", [{"role": "user", "content": "hi"}])
    client = Mock(); client.chat.return_value = "désolé"
    with pytest.raises(ValueError):
        run_debrief(client, "m", "C", "", MSGS)


def test_debrief_storage_never_reaches_ollama_options():
    opts = set_debrief({"temperature": 0.7}, normalize_debrief(RAW))
    assert get_debrief(opts)["interet"] == 7
    assert get_inference_only_options(opts) == {"temperature": 0.7}
    assert get_debrief(set_debrief(opts, None)) is None


def test_exports():
    msgs = [
        Message(role="user", content="Bonjour"),
        Message(role="assistant", content="*sourit* Salut; \"ça va\" ?",
                metadata={"mood": "amical", "gen": {"model": "m", "seed": 42, "num_ctx": 5120}}),
        Message(role="system", content="ignored"),
    ]
    md = export_markdown("Test", "Camille", "m", msgs, normalize_debrief(RAW, MSGS), "Mike")
    assert "## Débrief" in md and "7/10" in md and "seed=42" in md
    assert "😊 Amical" in md and "**Mike**" in md and "ignored" not in md
    assert "non retrouvées" in md
    csv_text = export_csv(msgs, "Camille", "Mike")
    assert csv_text.startswith("﻿") and csv_text.count("\n") == 3
    assert ",amical," in csv_text and csv_text.rstrip().endswith("m,,,,5120,42")
    assert safe_filename("Mon test / v2 ?", "md").startswith("personadock_Mon_test_v2_")
