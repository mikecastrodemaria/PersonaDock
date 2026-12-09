"""Normalisation du français avant synthèse vocale (TTS).

Les moteurs TTS locaux lisent mal les chiffres, symboles et sigles. Ce module
réécrit le texte « comme on le dit » : nombres en toutes lettres, montants,
pourcentages, heures, dates, téléphones, unités, abréviations et sigles, puis
applique un lexique de prononciation (mot → forme à prononcer).

Module pur : aucune dépendance réseau, aucune dépendance externe.
"""

import re
from typing import Dict, List, Mapping, Optional, Tuple

# ---------------------------------------------------------------------------
# Nombres en toutes lettres
# ---------------------------------------------------------------------------

_UNITS = [
    "zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit",
    "neuf", "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize",
    "dix-sept", "dix-huit", "dix-neuf",
]
_TENS = {20: "vingt", 30: "trente", 40: "quarante", 50: "cinquante", 60: "soixante"}
_SCALES = [(10 ** 9, "milliard"), (10 ** 6, "million")]
_MAX_NUMBER = 10 ** 12  # au-delà : lecture chiffre par chiffre


def _below_100(n: int) -> str:
    if n < 20:
        return _UNITS[n]
    if n < 70:
        tens, unit = (n // 10) * 10, n % 10
        if unit == 0:
            return _TENS[tens]
        if unit == 1:
            return f"{_TENS[tens]} et un"
        return f"{_TENS[tens]}-{_UNITS[unit]}"
    if n < 80:  # soixante-dix … soixante-dix-neuf
        if n == 71:
            return "soixante et onze"
        return f"soixante-{_UNITS[n - 60]}"
    if n == 80:
        return "quatre-vingts"
    return f"quatre-vingt-{_UNITS[n - 80]}"  # 81 … 99


def _below_1000(n: int) -> str:
    if n < 100:
        return _below_100(n)
    hundreds, rest = divmod(n, 100)
    head = "cent" if hundreds == 1 else f"{_UNITS[hundreds]} cent"
    if rest == 0:
        return head + ("s" if hundreds > 1 else "")
    return f"{head} {_below_100(rest)}"


def number_to_french(n: int, feminine: bool = False) -> str:
    """Écrit un entier en toutes lettres (« 49 » → « quarante-neuf »).

    ``feminine=True`` accorde le « un » final (« vingt et une minutes »).
    """
    if n < 0:
        return "moins " + number_to_french(-n, feminine)
    if n >= _MAX_NUMBER:
        return " ".join(_UNITS[int(d)] for d in str(n))
    if n == 0:
        return "zéro"

    parts: List[str] = []
    for value, name in _SCALES:
        count, n = divmod(n, value)
        if count:
            parts.append(f"{_below_1000(count)} {name}{'s' if count > 1 else ''}")
    thousands, n = divmod(n, 1000)
    if thousands:
        if thousands == 1:
            parts.append("mille")
        else:
            # « quatre-vingt mille », « deux cent mille » : pas de s devant mille
            prefix = _below_1000(thousands)
            if prefix.endswith(("cents", "vingts")):
                prefix = prefix[:-1]
            parts.append(f"{prefix} mille")
    if n:
        parts.append(_below_1000(n))

    words = " ".join(parts)
    if feminine and re.search(r"(?:^|[ -])un$", words):
        words += "e"
    return words


def _digits_to_french(digits: str) -> str:
    """Lit une suite de chiffres un par un (décimales avec zéros en tête)."""
    return " ".join(_UNITS[int(d)] for d in digits)


def _parse_int(raw: str) -> int:
    return int(re.sub(r"[^\d]", "", raw))


def _decimal_to_french(int_part: str, frac: str, feminine: bool = False) -> str:
    """« 3,5 » → « trois virgule cinq » ; « 3,05 » → « trois virgule zéro cinq »."""
    if not frac:
        return number_to_french(_parse_int(int_part), feminine)
    whole = number_to_french(_parse_int(int_part))
    if frac.startswith("0") or len(frac) > 3:
        spoken = _digits_to_french(frac)
    else:
        spoken = number_to_french(int(frac))
    return f"{whole} virgule {spoken}"


# Nombre « à la française » : 1 200 / 1 200 000 / 1.200.000 / 1200, décimales , ou .
_SP = r"[   ]"
_INT = rf"\d{{1,3}}(?:{_SP}\d{{3}})+(?!\d)|\d{{1,3}}(?:\.\d{{3}})+(?!\d)|\d+"
_NUM = rf"(?P<int>{_INT})(?:[,.](?P<frac>\d+))?"
_NUM_RE = re.compile(rf"(?<![\w,.])(?P<sign>[-−+])?{_NUM}(?![\w])")


def _spoken_number(match: "re.Match", feminine: bool = False) -> str:
    return _decimal_to_french(match.group("int"), match.group("frac") or "", feminine)


# ---------------------------------------------------------------------------
# Montants
# ---------------------------------------------------------------------------

_CURRENCIES = {
    "€": ("euro", "euros", "centime", "centimes"),
    "eur": ("euro", "euros", "centime", "centimes"),
    "$": ("dollar", "dollars", "cent", "cents"),
    "usd": ("dollar", "dollars", "cent", "cents"),
    "£": ("livre", "livres", "penny", "pence"),
    "chf": ("franc suisse", "francs suisses", "centime", "centimes"),
}
_MULTIPLIERS = {"k": 1_000, "K": 1_000, "M": 1_000_000, "Md": 1_000_000_000}
_CUR = r"€|\$|£|EUR\b|USD\b|CHF\b"
_MONEY_AFTER_RE = re.compile(
    rf"(?<![\w,.]){_NUM}{_SP}?(?P<mult>Md|[kKM])?(?P<cur>{_CUR})"
    rf"(?:{_SP}?/{_SP}?(?P<per>[a-zA-Zéèû]+))?"
)
_MONEY_BEFORE_RE = re.compile(rf"(?P<cur>[€$£]){_SP}?{_NUM}(?![\w])")
_PER = {
    "mois": "par mois", "an": "par an", "ans": "par an", "jour": "par jour", "j": "par jour",
    "h": "de l'heure", "heure": "de l'heure", "semaine": "par semaine",
    "pers": "par personne", "personne": "par personne", "utilisateur": "par utilisateur",
    "user": "par utilisateur", "kg": "le kilo", "l": "le litre", "m": "le mètre",
    "unité": "l'unité", "min": "la minute",
}


def _money_words(int_raw: str, frac: str, mult: Optional[str], cur: str) -> str:
    one, many, cent_one, cent_many = _CURRENCIES[cur.lower()]
    amount = _parse_int(int_raw)

    if mult:
        # 10 k€ → dix mille euros ; 2,5 M€ → deux virgule cinq millions d'euros
        factor = _MULTIPLIERS[mult]
        scaled = amount * factor
        if frac:
            scaled += int(round(int(frac) / (10 ** len(frac)) * factor))
        if factor >= 1_000_000 and frac:
            scale_name = "millions" if factor == 1_000_000 else "milliards"
            return f"{_decimal_to_french(int_raw, frac)} {scale_name} d'{many}" \
                if many[0] in "aeiou" else f"{_decimal_to_french(int_raw, frac)} {scale_name} de {many}"
        words = number_to_french(scaled)
        if scaled and scaled % 1_000_000 == 0:
            return f"{words} d'{many}" if many[0] in "aeiou" else f"{words} de {many}"
        return f"{words} {many}"

    if frac and len(frac) > 2:
        return f"{_decimal_to_french(int_raw, frac)} {many}"

    cents = int(frac.ljust(2, "0")) if frac else 0
    if amount == 0 and cents:
        return f"{number_to_french(cents)} {cent_one if cents == 1 else cent_many}"
    words = f"{number_to_french(amount)} {one if amount <= 1 else many}"
    if amount and amount % 1_000_000 == 0:
        words = f"{number_to_french(amount)} d'{many}" if many[0] in "aeiou" \
            else f"{number_to_french(amount)} de {many}"
    if cents:
        words += f" {number_to_french(cents)}"
    return words


def _replace_money(text: str) -> str:
    def after(m: "re.Match") -> str:
        words = _money_words(m.group("int"), m.group("frac") or "", m.group("mult"), m.group("cur"))
        per = m.group("per")
        if per:
            spoken_per = _PER.get(per.lower())
            words += f" {spoken_per}" if spoken_per else f" par {per}"
        return words

    def before(m: "re.Match") -> str:
        return _money_words(m.group("int"), m.group("frac") or "", None, m.group("cur"))

    text = _MONEY_AFTER_RE.sub(after, text)
    return _MONEY_BEFORE_RE.sub(before, text)


# ---------------------------------------------------------------------------
# Heures, dates, téléphones
# ---------------------------------------------------------------------------

_TIME_RE = re.compile(
    rf"(?<![\w:,.])(?P<h>[01]?\d|2[0-3]){_SP}?(?:[hH]{_SP}?(?P<m>[0-5]\d)?|:(?P<m2>[0-5]\d))(?![\w:])"
)
_AROUND_THE_CLOCK_RE = re.compile(r"(?<!\w)24\s?h?\s?/\s?24(?:\s?h)?(?:\s?(?:,|et)?\s?7\s?j?\s?/\s?7(?:\s?j)?)?(?!\w)", re.I)
_SEVEN_DAYS_RE = re.compile(r"(?<!\w)7\s?j?\s?/\s?7(?:\s?j)?(?!\w)", re.I)
_24_7_RE = re.compile(r"(?<![\w/])24\s?/\s?7(?![\w/])")

_MONTHS = [
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
    "septembre", "octobre", "novembre", "décembre",
]
_DATE_RE = re.compile(r"(?<![\w/])(?P<d>0?[1-9]|[12]\d|3[01])/(?P<mo>0?[1-9]|1[0-2])(?:/(?P<y>\d{4}|\d{2}))?(?![\w/])")
_FRACTION_RE = re.compile(r"(?<![\w/,.])(?P<a>\d{1,3})/(?P<b>\d{1,3})(?![\w/])")
_FRACTIONS = {
    ("1", "2"): "un demi", ("1", "3"): "un tiers", ("2", "3"): "deux tiers",
    ("1", "4"): "un quart", ("3", "4"): "trois quarts",
}
_PHONE_RE = re.compile(r"(?<![\w+])(?:\+33[ .]?(?P<first>[1-9])|(?P<zero>0[1-9]))(?P<rest>(?:[ .-]?\d{2}){4})(?!\d)")


def _replace_times(text: str) -> str:
    def around(m: "re.Match") -> str:
        spoken = "vingt-quatre heures sur vingt-quatre"
        if "7" in m.group(0).replace("24", ""):
            spoken += ", sept jours sur sept"
        return spoken

    text = _AROUND_THE_CLOCK_RE.sub(around, text)
    text = _24_7_RE.sub("vingt-quatre heures sur vingt-quatre, sept jours sur sept", text)
    text = _SEVEN_DAYS_RE.sub("sept jours sur sept", text)

    def clock(m: "re.Match") -> str:
        hour = int(m.group("h"))
        minutes = m.group("m") or m.group("m2")
        words = f"{number_to_french(hour, feminine=True)} heure{'s' if hour > 1 else ''}"
        if minutes and int(minutes):
            words += f" {number_to_french(int(minutes), feminine=True)}"
        return words

    return _TIME_RE.sub(clock, text)


def _replace_dates(text: str) -> str:
    def date(m: "re.Match") -> str:
        day, month, year = int(m.group("d")), int(m.group("mo")), m.group("y")
        if not year:
            return m.group(0)  # « 9/10 », « 1/3 » : note ou fraction, pas une date
        words = f"{'premier' if day == 1 else number_to_french(day)} {_MONTHS[month - 1]}"
        if year:
            full = int(year) if len(year) == 4 else 2000 + int(year)
            words += f" {number_to_french(full)}"
        return words

    text = _DATE_RE.sub(date, text)

    def fraction(m: "re.Match") -> str:
        known = _FRACTIONS.get((m.group("a"), m.group("b")))
        return known or f"{m.group('a')} sur {m.group('b')}"

    return _FRACTION_RE.sub(fraction, text)


def _replace_phones(text: str) -> str:
    def phone(m: "re.Match") -> str:
        pairs = re.findall(r"\d{2}", m.group("rest"))
        if m.group("zero"):
            head = f"zéro {_UNITS[int(m.group('zero')[1])]}"
        else:
            head = f"plus trente-trois {_UNITS[int(m.group('first'))]}"
        spoken = [head]
        for pair in pairs:
            spoken.append(f"zéro {_UNITS[int(pair[1])]}" if pair[0] == "0" else number_to_french(int(pair)))
        return ", ".join(spoken)

    return _PHONE_RE.sub(phone, text)


# ---------------------------------------------------------------------------
# Pourcentages, ordinaux, unités
# ---------------------------------------------------------------------------

_PERCENT_RE = re.compile(rf"(?<![\w,.])(?P<sign>[-−+])?{_NUM}{_SP}?(?P<sym>%|‰)")
_ORDINAL_RE = re.compile(r"(?<![\w,.])(?P<n>\d+)(?P<suf>ère|ere|re|er|ème|eme|nde|nd|e)(?P<pl>s)?(?![\w])")
_ROMAN_CENTURY_RE = re.compile(r"\b(?P<r>[IVX]{1,5})(?P<suf>e|ème)\s+(?P<w>siècles?)\b")
_ROMAN = {"I": 1, "V": 5, "X": 10}

# (singulier, pluriel, féminin)
_UNIT_WORDS: Dict[str, Tuple[str, str, bool]] = {
    "km/h": ("kilomètre heure", "kilomètres heure", False),
    "km": ("kilomètre", "kilomètres", False),
    "m²": ("mètre carré", "mètres carrés", False),
    "m2": ("mètre carré", "mètres carrés", False),
    "m³": ("mètre cube", "mètres cubes", False),
    "cm": ("centimètre", "centimètres", False),
    "mm": ("millimètre", "millimètres", False),
    "m": ("mètre", "mètres", False),
    "kg": ("kilo", "kilos", False),
    "mg": ("milligramme", "milligrammes", False),
    "g": ("gramme", "grammes", False),
    "ml": ("millilitre", "millilitres", False),
    "cl": ("centilitre", "centilitres", False),
    "kWh": ("kilowattheure", "kilowattheures", False),
    "kW": ("kilowatt", "kilowatts", False),
    "Go": ("giga-octet", "giga-octets", False),
    "Mo": ("méga-octet", "méga-octets", False),
    "Ko": ("kilo-octet", "kilo-octets", False),
    "To": ("téra-octet", "téra-octets", False),
    "°C": ("degré", "degrés", False),
    "°": ("degré", "degrés", False),
    "min": ("minute", "minutes", True),
    "mn": ("minute", "minutes", True),
    "sec": ("seconde", "secondes", True),
    "ms": ("milliseconde", "millisecondes", True),
    "h": ("heure", "heures", True),
    "j": ("jour", "jours", False),
}
_UNIT_RE = re.compile(
    rf"(?<![\w,.])(?P<sign>[-−+])?{_NUM}{_SP}?(?P<unit>"
    + "|".join(re.escape(u) for u in sorted(_UNIT_WORDS, key=len, reverse=True))
    + r")(?![\w²³°/'’])"
)
_MULTIPLY_RE = re.compile(rf"(?<![\w,.])[xX×]{_SP}?(?=\d)")
_RANGE_RE = re.compile(r"(?<=\d)(?:-|\s?[–—]\s?)(?=\d)")
_NUMERO_RE = re.compile(r"(?<!\w)[nN]°\s?(?=\d)")


def _sign_words(sign: Optional[str]) -> str:
    if sign in ("-", "−"):
        return "moins "
    if sign == "+":
        return "plus "
    return ""


def _replace_percentages(text: str) -> str:
    def percent(m: "re.Match") -> str:
        unit = "pour cent" if m.group("sym") == "%" else "pour mille"
        return f"{_sign_words(m.group('sign'))}{_spoken_number(m)} {unit}"

    return _PERCENT_RE.sub(percent, text)


def _ordinal_words(n: int, suffix: str) -> str:
    feminine = suffix in ("ère", "ere", "re", "nde")
    if n == 1:
        return "première" if feminine else "premier"
    if n == 2 and suffix in ("nd", "nde"):
        return "seconde" if feminine else "second"
    base = number_to_french(n)
    if base.endswith("cinq"):
        return base + "uième"
    if base.endswith("neuf"):
        return base[:-1] + "vième"
    if base.endswith(("vingts", "cents")):
        base = base[:-1]
    if base.endswith("e"):
        base = base[:-1]
    return base + "ième"


def _replace_ordinals(text: str) -> str:
    def roman(m: "re.Match") -> str:
        value, prev = 0, 0
        for ch in reversed(m.group("r")):
            cur = _ROMAN[ch]
            value += -cur if cur < prev else cur
            prev = max(prev, cur)
        return f"{_ordinal_words(value, 'e')} {m.group('w')}"

    def ordinal(m: "re.Match") -> str:
        return _ordinal_words(int(m.group("n")), m.group("suf")) + (m.group("pl") or "")

    text = _ROMAN_CENTURY_RE.sub(roman, text)
    return _ORDINAL_RE.sub(ordinal, text)


def _replace_units(text: str) -> str:
    def unit(m: "re.Match") -> str:
        one, many, feminine = _UNIT_WORDS[m.group("unit")]
        value = _parse_int(m.group("int"))
        plural = value >= 2
        return f"{_sign_words(m.group('sign'))}{_spoken_number(m, feminine=feminine)} {many if plural else one}"

    return _UNIT_RE.sub(unit, text)


def _replace_numbers(text: str) -> str:
    def number(m: "re.Match") -> str:
        raw_int = m.group("int")
        prefix = _sign_words(m.group("sign"))
        if raw_int.isdigit() and len(raw_int) > 1 and raw_int.startswith("0") and not m.group("frac"):
            return prefix + _digits_to_french(raw_int)  # codes : « 007 », « 0800 »
        return prefix + _spoken_number(m)

    return _NUM_RE.sub(number, text)


# ---------------------------------------------------------------------------
# Abréviations et sigles
# ---------------------------------------------------------------------------

# (motif, remplacement) — appliqués dans l'ordre, sensibles à la casse sauf mention
_ABBREVIATIONS: List[Tuple["re.Pattern", str]] = [
    (re.compile(r"\bMM\.(?=\s)"), "messieurs"),
    (re.compile(r"\bMmes\b\.?"), "mesdames"),
    (re.compile(r"\bMlles\b\.?"), "mesdemoiselles"),
    (re.compile(r"\bMme\b\.?"), "madame"),
    (re.compile(r"\bMlle\b\.?"), "mademoiselle"),
    (re.compile(r"\bM\.(?=\s+[A-ZÀ-Ý])"), "monsieur"),
    (re.compile(r"\bDr\b\.?(?=\s+[A-ZÀ-Ý])"), "docteur"),
    (re.compile(r"\bPr\b\.?(?=\s+[A-ZÀ-Ý])"), "professeur"),
    (re.compile(r"\bSt-(?=[A-ZÀ-Ý])"), "Saint-"),
    (re.compile(r"\bSte-(?=[A-ZÀ-Ý])"), "Sainte-"),
    (re.compile(r"\betc\b\.*(?P<end>\s*$|\s+(?=[A-ZÀ-Ý]))?", re.I),
     lambda m: "et cetera" + ("." + m.group("end") if m.group("end") is not None else "")),
    (re.compile(r"\bc\.?-?\s?[àa]\.?-?\s?d\.?(?!\w)", re.I), "c'est-à-dire"),
    (re.compile(r"\bp(?:ar)?\.?\s?ex\.(?!\w)", re.I), "par exemple"),
    (re.compile(r"\bcf\.?(?=\s)", re.I), "confer"),
    (re.compile(r"\benv\.(?=\s)", re.I), "environ"),
    (re.compile(r"\bmax\.(?=\s)", re.I), "maximum"),
    (re.compile(r"\btél\.?(?=\s|:)", re.I), "téléphone"),
    (re.compile(r"\br(?:dv|\.d\.v\.)(?!\w)", re.I), "rendez-vous"),
    (re.compile(r"\bsvp\b", re.I), "s'il vous plaît"),
    (re.compile(r"\bstp\b", re.I), "s'il te plaît"),
    (re.compile(r"\bn\.?b\.(?=\s)", re.I), "nota bene"),
    (re.compile(r"\bvs\b\.?", re.I), "versus"),
    (re.compile(r"\bHT\b"), "hors taxes"),
    (re.compile(r"\bTTC\b"), "toutes taxes comprises"),
    (re.compile(r"\bB2B\b", re.I), "bi tou bi"),
    (re.compile(r"\bB2C\b", re.I), "bi tou ci"),
    (re.compile(r"\bQ([1-4])\b"), lambda m: ["premier", "deuxième", "troisième", "quatrième"][int(m.group(1)) - 1] + " trimestre"),
    (re.compile(r"\s?&\s?"), " et "),
    (re.compile(r"(?<=\w)\s?@\s?(?=\w)"), " arobase "),
    (re.compile(r"(?<=\d)\s?\+\s?(?=\d)"), " plus "),
    (re.compile(r"(?<=\w)\s=\s(?=\w)"), " égale "),
    (re.compile(r"\s\+\s"), " plus "),
]

_LETTER_NAMES = {
    "A": "a", "B": "bé", "C": "cé", "D": "dé", "E": "eu", "F": "effe", "G": "gé",
    "H": "ache", "I": "i", "J": "ji", "K": "ka", "L": "elle", "M": "emme",
    "N": "enne", "O": "o", "P": "pé", "Q": "ku", "R": "erre", "S": "esse",
    "T": "té", "U": "u", "V": "vé", "W": "double vé", "X": "ixe", "Y": "i grec",
    "Z": "zède",
}

# Sigles contenant des voyelles mais qu'on épelle quand même
_SPELLED_ACRONYMS = {
    "TVA", "CDI", "PME", "TPE", "ETI", "SAV", "SEO", "KPI", "IA", "API", "URL",
    "USA", "UE", "ONG", "RSE", "CSE", "PIB", "DAF", "DSI", "PDF", "CEO", "CTO",
    "CFO", "COO", "UX", "UI", "OKR", "CTA", "CPA", "QR", "SARL", "EURL", "BPI",
    "ADN", "ARN", "IRM", "EDF", "OGM", "OPA", "PEA", "PEL", "SCI", "SCPI", "ISR",
    "ESG", "MVP", "POC", "ERP", "FAI", "USB",
}
# Sigles/acronymes qui se prononcent comme des mots : jamais épelés
_PRONOUNCED_ACRONYMS = {
    "SIRET", "SIREN", "INSEE", "URSSAF", "CNIL", "IBAN", "RIB", "SMIC",
    "OTAN", "ONU", "NASA", "UNESCO", "CAC", "FIFA", "UEFA", "OVNI", "SIDA", "COVID",
}
_ACRONYM_RE = re.compile(r"(?<!\w)(?P<a>[A-Z]{2,6})(?P<pl>s)?(?!\w)")
_ROMAN_ONLY_RE = re.compile(r"^[IVX]+$")
_DOTTED_ACRONYM_RE = re.compile(r"(?<!\w)((?:[A-Z]\.){2,6})(?!\w)")


def spell_acronym(acronym: str) -> str:
    """« TVA » → « té vé a » (noms de lettres français)."""
    return " ".join(_LETTER_NAMES.get(ch, ch) for ch in acronym.upper() if ch.isalpha())


def _replace_acronyms(text: str) -> str:
    def dotted(m: "re.Match") -> str:
        return spell_acronym(m.group(1))

    def acronym(m: "re.Match") -> str:
        word = m.group("a")
        if word in _PRONOUNCED_ACRONYMS or _ROMAN_ONLY_RE.match(word):
            return m.group(0)  # « Louis XV », « OTAN » : laissés au moteur vocal
        no_vowel = not re.search(r"[AEIOUY]", word)
        if no_vowel or word in _SPELLED_ACRONYMS:
            return spell_acronym(word)
        return m.group(0)

    text = _DOTTED_ACRONYM_RE.sub(dotted, text)
    return _ACRONYM_RE.sub(acronym, text)


def _replace_abbreviations(text: str) -> str:
    for pattern, replacement in _ABBREVIATIONS:
        text = pattern.sub(replacement, text)
    return text


# ---------------------------------------------------------------------------
# Lexique de prononciation
# ---------------------------------------------------------------------------

# Un caractère de la zone d'usage privé par entrée : absent d'un texte normal,
# et sans chiffre ni lettre que les règles suivantes pourraient réécrire.
_PUA_START = 0xE000
_PUA_MAX = 6000
_PLACEHOLDER_RE = re.compile("[\ue000-\uf770]")


def clean_lexicon(lexicon: Optional[Mapping]) -> Dict[str, str]:
    """Garde les entrées valides (clé et valeur non vides), en chaînes."""
    if not isinstance(lexicon, Mapping):
        return {}
    cleaned: Dict[str, str] = {}
    for word, spoken in lexicon.items():
        word, spoken = str(word or "").strip(), str(spoken or "").strip()
        if word and spoken:
            cleaned[word] = spoken
    return cleaned


def merge_lexicons(*lexicons: Optional[Mapping]) -> Dict[str, str]:
    """Fusionne des lexiques ; le dernier l'emporte, sans tenir compte de la casse."""
    merged: Dict[str, Tuple[str, str]] = {}
    for lexicon in lexicons:
        for word, spoken in clean_lexicon(lexicon).items():
            merged[word.casefold()] = (word, spoken)
    return {word: spoken for word, spoken in merged.values()}


def parse_lexicon_text(text: str) -> Dict[str, str]:
    """Lit un lexique saisi ligne par ligne : ``mot = prononciation``.

    Séparateurs acceptés : ``=``, ``=>``, ``->``, ``→``. Lignes vides et lignes
    commençant par ``#`` ignorées.
    """
    lexicon: Dict[str, str] = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = re.split(r"\s*(?:=>|->|→|=)\s*", line, maxsplit=1)
        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
            lexicon[parts[0].strip()] = parts[1].strip()
    return lexicon


def format_lexicon_text(lexicon: Optional[Mapping]) -> str:
    """Inverse de :func:`parse_lexicon_text`."""
    return "\n".join(f"{word} = {spoken}" for word, spoken in clean_lexicon(lexicon).items())


def _protect_lexicon(text: str, lexicon: Optional[Mapping]) -> Tuple[str, List[str]]:
    """Remplace chaque mot du lexique par un jeton protégé du reste du traitement."""
    entries = clean_lexicon(lexicon)
    if not entries:
        return text, []
    by_key = {word.casefold(): spoken for word, spoken in entries.items()}
    alternatives = sorted(entries, key=len, reverse=True)  # le plus long d'abord
    pattern = re.compile(
        r"(?<![\w])(?:" + "|".join(re.escape(w) for w in alternatives) + r")(?![\w])",
        re.IGNORECASE,
    )
    protected: List[str] = []

    def swap(m: "re.Match") -> str:
        if len(protected) >= _PUA_MAX:
            return by_key[m.group(0).casefold()]
        protected.append(by_key[m.group(0).casefold()])
        return chr(_PUA_START + len(protected) - 1)

    return pattern.sub(swap, text), protected


def _restore_lexicon(text: str, protected: List[str]) -> str:
    if not protected:
        return text
    def restore(m: "re.Match") -> str:
        index = ord(m.group(0)) - _PUA_START
        return protected[index] if index < len(protected) else ""

    return _PLACEHOLDER_RE.sub(restore, text)


def apply_lexicon(text: str, lexicon: Optional[Mapping]) -> str:
    """Applique seulement le lexique (mots entiers, casse ignorée)."""
    if not text:
        return ""
    protected_text, protected = _protect_lexicon(_PLACEHOLDER_RE.sub("", text), lexicon)
    return _restore_lexicon(protected_text, protected)


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------

def normalize_french(
    text: str,
    lexicon: Optional[Mapping] = None,
    spell_acronyms: bool = True,
) -> str:
    """Réécrit ``text`` tel qu'il doit être prononcé en français.

    Le lexique est appliqué en premier et ses formes sont protégées : ce que
    l'utilisateur a écrit est envoyé tel quel au moteur vocal.
    """
    if not text:
        return ""

    text = _PLACEHOLDER_RE.sub("", text)
    text, protected = _protect_lexicon(text, lexicon)

    text = _replace_phones(text)
    text = _replace_times(text)
    text = _replace_dates(text)
    text = _RANGE_RE.sub(" à ", text)
    text = _replace_money(text)
    text = _replace_percentages(text)
    text = _replace_abbreviations(text)
    text = _replace_ordinals(text)
    text = _replace_units(text)
    text = _NUMERO_RE.sub("numéro ", text)
    text = _MULTIPLY_RE.sub("fois ", text)
    if spell_acronyms:
        text = _replace_acronyms(text)
    text = _replace_numbers(text)

    text = _restore_lexicon(text, protected)
    return re.sub(r"[ \t  ]+", " ", text).strip()
