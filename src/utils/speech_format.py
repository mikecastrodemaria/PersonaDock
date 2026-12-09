"""Display formatting for persona replies: spoken words in bold, thoughts and
actions (``*...*``) left in regular italic.

Display only — the stored message, the prompt sent to the model and the text
sent to TTS are never changed.
"""

import html
import re

_ACTION = re.compile(r"(?<!\*)\*(?!\*)[^*\n]+?(?<!\*)\*(?!\*)")
_BOLD = re.compile(r"\*\*([^*\n]+?)\*\*")
_PREFIX = re.compile(r"^(\s*(?:#{1,6}\s+|>\s*|[-+]\s+|\d+[.)]\s+)*)")
_HAS_WORD = re.compile(r"\w")
_LEAD_WS = re.compile(r"^\s*")
_LEAD_GLUED = re.compile(r"^[^\w\s]*\s*")
_TRAIL_WS = re.compile(r"\s*$")
_TRAIL_GLUED = re.compile(r"\s*[^\w\s]*$")


def _bold(segment: str, after_action: bool = False, before_action: bool = False) -> str:
    """Wrap the spoken core of ``segment`` in ``**``.

    Outer spaces stay outside, and so does punctuation glued to a neighbouring
    ``*action*`` (``*rit*, puis``): ``**`` touching ``*`` would not render.
    """
    if not _HAS_WORD.search(segment):
        return segment
    lead = (_LEAD_GLUED if after_action and not segment[:1].isspace() else _LEAD_WS).match(segment).group(0)
    rest = segment[len(lead):]
    trail = (_TRAIL_GLUED if before_action and not rest[-1:].isspace() else _TRAIL_WS).search(rest).group(0)
    core = rest[: len(rest) - len(trail)] if trail else rest
    if not core or (after_action and not lead) or (before_action and not trail):
        return segment  # a word glued straight to an action: leave it as written
    return f"{lead}**{core}**{trail}"


def _format_line(line: str) -> str:
    if not line.strip() or set(line.strip()) <= set("-_*= "):
        return line
    prefix = _PREFIX.match(line).group(1)
    body = _BOLD.sub(r"\1", line[len(prefix):])  # everything spoken is bold anyway

    # While streaming, an action may be opened but not closed yet: leave that tail alone.
    tail = ""
    rest = _ACTION.sub("", body)
    if "*" in rest:
        cut = body.rfind("*")
        body, tail = body[:cut], body[cut:]

    out, pos = [], 0
    for m in _ACTION.finditer(body):
        out.append(_bold(body[pos:m.start()], after_action=pos > 0, before_action=True))
        out.append(m.group(0))
        pos = m.end()
    out.append(_bold(body[pos:], after_action=pos > 0, before_action=bool(tail)))
    return prefix + "".join(out) + tail


def emphasize_speech(text: str) -> str:
    """Return ``text`` with spoken parts in bold and ``*actions*`` untouched."""
    if not text or "```" in text or "`" in text or "|" in text:
        return text
    return "\n".join(_format_line(line) for line in text.split("\n"))


_HTML_BOLD = re.compile(r"\*\*([^*\n]+?)\*\*")
_HTML_ITALIC = re.compile(r"(?<!\*)\*(?!\*)([^*\n]+?)(?<!\*)\*(?!\*)")


def speech_to_html(text: str, emphasize: bool = True) -> str:
    """Render a message as safe inline HTML for the Conversation Mode bubbles.

    The text is HTML-escaped first, so nothing a user or a model writes is
    interpreted as markup; only ``**bold**``, ``*italic*`` and line breaks are
    turned into tags. With ``emphasize`` the spoken parts are bolded first.
    """
    if not text:
        return ""
    out = html.escape(emphasize_speech(text) if emphasize else text, quote=False)
    out = _HTML_BOLD.sub(r"<strong>\1</strong>", out)
    out = _HTML_ITALIC.sub(r"<em>\1</em>", out)
    return out.replace("\n", "<br>")
