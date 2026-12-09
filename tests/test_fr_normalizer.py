"""Tests for French text normalization before speech synthesis."""

import pytest

from core.fr_normalizer import (
    apply_lexicon,
    clean_lexicon,
    format_lexicon_text,
    merge_lexicons,
    normalize_french,
    number_to_french,
    parse_lexicon_text,
    spell_acronym,
)
from core.ollama_client import OllamaClient


@pytest.mark.parametrize("n, expected", [
    (0, "zéro"), (1, "un"), (16, "seize"), (17, "dix-sept"), (21, "vingt et un"),
    (49, "quarante-neuf"), (70, "soixante-dix"), (71, "soixante et onze"),
    (80, "quatre-vingts"), (81, "quatre-vingt-un"), (91, "quatre-vingt-onze"),
    (99, "quatre-vingt-dix-neuf"), (100, "cent"), (101, "cent un"), (200, "deux cents"),
    (201, "deux cent un"), (1000, "mille"), (1200, "mille deux cents"),
    (1998, "mille neuf cent quatre-vingt-dix-huit"), (2025, "deux mille vingt-cinq"),
    (80000, "quatre-vingt mille"), (200000, "deux cent mille"),
    (1000000, "un million"), (2500000, "deux millions cinq cent mille"),
    (2000000000, "deux milliards"), (-5, "moins cinq"),
])
def test_number_to_french(n, expected):
    assert number_to_french(n) == expected


def test_number_feminine_agreement():
    assert number_to_french(1, feminine=True) == "une"
    assert number_to_french(21, feminine=True) == "vingt et une"
    assert number_to_french(11, feminine=True) == "onze"


@pytest.mark.parametrize("text, expected", [
    # Montants
    ("49 €", "quarante-neuf euros"),
    ("49€", "quarante-neuf euros"),
    ("1 €", "un euro"),
    ("49,90 €", "quarante-neuf euros quatre-vingt-dix"),
    ("0,50 €", "cinquante centimes"),
    ("1 200 € HT", "mille deux cents euros hors taxes"),
    ("1 200 €", "mille deux cents euros"),
    ("10 k€", "dix mille euros"),
    ("2,5 M€", "deux virgule cinq millions d'euros"),
    ("2 000 000 €", "deux millions d'euros"),
    ("$49", "quarante-neuf dollars"),
    ("49€/mois", "quarante-neuf euros par mois"),
    ("99 € TTC", "quatre-vingt-dix-neuf euros toutes taxes comprises"),
    # Pourcentages
    ("20 %", "vingt pour cent"),
    ("3,5%", "trois virgule cinq pour cent"),
    ("-20 %", "moins vingt pour cent"),
    ("20-30 %", "vingt à trente pour cent"),
    # Heures
    ("14h30", "quatorze heures trente"),
    ("9h", "neuf heures"),
    ("1h", "une heure"),
    ("21 h", "vingt et une heures"),
    ("14:30", "quatorze heures trente"),
    ("14h00", "quatorze heures"),
    ("48h", "quarante-huit heures"),
    ("24h/24 et 7j/7", "vingt-quatre heures sur vingt-quatre, sept jours sur sept"),
    ("24/7", "vingt-quatre heures sur vingt-quatre, sept jours sur sept"),
    # Dates, fractions, téléphones
    ("le 12/03/2025", "le douze mars deux mille vingt-cinq"),
    ("le 1/01/2026", "le premier janvier deux mille vingt-six"),
    ("note de 9/10", "note de neuf sur dix"),
    ("1/3 des clients", "un tiers des clients"),
    ("06 12 34 56 78", "zéro six, douze, trente-quatre, cinquante-six, soixante-dix-huit"),
    # Nombres, ordinaux, unités
    ("en 2024.", "en deux mille vingt-quatre."),
    ("3,05", "trois virgule zéro cinq"),
    ("12 000 clients", "douze mille clients"),
    ("1er, 2e, 3ème, 1re", "premier, deuxième, troisième, première"),
    ("le XXIe siècle", "le vingt et unième siècle"),
    ("5 km en 21 min", "cinq kilomètres en vingt et une minutes"),
    ("-5 °C", "moins cinq degrés"),
    ("100 m²", "cent mètres carrés"),
    ("n°5", "numéro cinq"),
    ("x2", "fois deux"),
    ("2024-2025", "deux mille vingt-quatre à deux mille vingt-cinq"),
    ("007", "zéro zéro sept"),
    # Abréviations
    ("M. Dupont et Mme Martin", "monsieur Dupont et madame Martin"),
    ("Dr Martin", "docteur Martin"),
    ("des pommes, etc. Ensuite", "des pommes, et cetera. Ensuite"),
    ("c.-à-d. demain", "c'est-à-dire demain"),
    ("p. ex. ici", "par exemple ici"),
    ("RDV demain svp", "rendez-vous demain s'il vous plaît"),
    ("R&D", "R et D"),
    ("B2B", "bi tou bi"),
    # Sigles
    ("la TVA", "la té vé a"),
    ("le PDG de la SNCF", "le pé dé gé de la esse enne cé effe"),
    ("l'IA", "l'i a"),
])
def test_normalize_french(text, expected):
    assert normalize_french(text) == expected


@pytest.mark.parametrize("text", [
    "5 hommes",        # « h » n'est pas une heure ici
    "Louis XIV",       # chiffres romains
    "OTAN", "NON", "OUI MERCI",  # acronymes prononcés et mots en capitales
    "3D et A4",        # références collées à des lettres
    "format 16:9",
])
def test_normalize_french_leaves_alone(text):
    expected = {"5 hommes": "cinq hommes", "format 16:9": "format seize:neuf"}.get(text, text)
    assert normalize_french(text) == expected


def test_normalize_can_keep_acronyms():
    assert normalize_french("la TVA à 20 %", spell_acronyms=False) == "la TVA à vingt pour cent"


def test_normalize_empty_and_plain_text():
    assert normalize_french("") == ""
    assert normalize_french("Bonjour, comment allez-vous ?") == "Bonjour, comment allez-vous ?"


def test_spell_acronym():
    assert spell_acronym("SNCF") == "esse enne cé effe"
    assert spell_acronym("S.A.V.") == "esse a vé"


# ── Lexique ────────────────────────────────────────────────────────────────

def test_lexicon_whole_words_case_insensitive():
    lexicon = {"free": "fri"}
    assert apply_lexicon("Free et FREE, pas freebox", lexicon) == "fri et fri, pas freebox"


def test_lexicon_longest_entry_wins():
    lexicon = {"Google": "gougueule", "Google Ads": "gougueule adz"}
    assert apply_lexicon("Google Ads ou Google", lexicon) == "gougueule adz ou gougueule"


def test_lexicon_output_is_not_renormalized():
    # La forme choisie est envoyée telle quelle, même si elle contient chiffres ou sigles
    lexicon = {"B2B": "bé 2 bé", "iPhone": "aïe-fone", "TVA": "TVA"}
    out = normalize_french("Le iPhone 15 en B2B, TVA 20 %", lexicon=lexicon)
    assert out == "Le aïe-fone quinze en bé 2 bé, TVA vingt pour cent"


def test_lexicon_handles_symbols_and_many_entries():
    assert apply_lexicon("J'aime le C++ !", {"C++": "cé plus plus"}) == "J'aime le cé plus plus !"
    lexicon = {f"mot{i}": f"forme{i}" for i in range(300)}
    assert normalize_french("mot7 et mot299 valent 3 €", lexicon=lexicon) == "forme7 et forme299 valent trois euros"


def test_lexicon_ignores_private_use_characters_in_input():
    assert normalize_french("abc  def", lexicon={"abc": "x"}) == "x def"


def test_lexicon_text_round_trip():
    text = "# marques\niPhone = aïe-fone\nSaaS -> sasse\n\nligne invalide\nNike => naïki\n = vide\n"
    lexicon = parse_lexicon_text(text)
    assert lexicon == {"iPhone": "aïe-fone", "SaaS": "sasse", "Nike": "naïki"}
    assert parse_lexicon_text(format_lexicon_text(lexicon)) == lexicon


def test_clean_and_merge_lexicons():
    assert clean_lexicon({"a": "b", "": "x", "c": " ", 5: 6}) == {"a": "b", "5": "6"}
    assert clean_lexicon("pas un dict") == {} and clean_lexicon(None) == {}
    merged = merge_lexicons({"Free": "fri", "Nike": "nik"}, {"free": "frie"}, None)
    assert merged == {"free": "frie", "Nike": "nik"}


# ── Intégration avec le nettoyage roleplay ─────────────────────────────────

def test_prepare_text_for_tts_default_is_unchanged():
    raw = '*sourit* **Super** offre à 49 € !'
    assert OllamaClient.prepare_text_for_tts(raw) == "Super offre à 49 € !"


def test_prepare_text_for_tts_with_normalization_and_lexicon():
    raw = '*sourit* « Le **PersonaDock** coûte 49 € HT, soit -20 % ! »'
    out = OllamaClient.prepare_text_for_tts(
        raw, normalize_fr=True, lexicon={"PersonaDock": "personna doc"}
    )
    assert out == "Le personna doc coûte quarante-neuf euros hors taxes, soit moins vingt pour cent !"


def test_prepare_text_for_tts_lexicon_without_normalization():
    out = OllamaClient.prepare_text_for_tts("Nike costs 49 €", lexicon={"Nike": "naïki"})
    assert out == "naïki costs 49 €"
