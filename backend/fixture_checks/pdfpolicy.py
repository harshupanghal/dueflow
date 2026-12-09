"""PDF deny-list (NFR2.4). Pure: it judges a plain description and reads no file.

The description is made by ``pdfreader`` after it walked the whole object graph, following references
and action chains. Names are written without the leading slash. Anything it cannot judge is refused.
"""

from __future__ import annotations

from collections.abc import Mapping

DENIED_KEYS = (
    "OpenAction",
    "AA",
    "AcroForm",
    "XFA",
    "JavaScript",
    "JS",
    "EmbeddedFiles",
    "EF",
    "RichMedia",
    "Encrypt",
)
DENIED_ANNOTATIONS = ("FileAttachment", "RichMedia", "Movie", "Sound", "Screen")
DENIED_ACTIONS = (
    "JavaScript",
    "Launch",
    "URI",
    "SubmitForm",
    "ImportData",
    "GoToR",
    "GoToE",
    "Rendition",
)
PAGE_NAVIGATION = frozenset({"NextPage", "PrevPage", "FirstPage", "LastPage"})
_INCOMPLETE = "pdf description is incomplete"


def _names(description: Mapping[str, object], key: str) -> frozenset[str] | None:
    value = description.get(key)
    if not isinstance(value, (list, tuple, set, frozenset)) or not all(
        isinstance(v, str) for v in value
    ):
        return None
    return frozenset(value)


def check_pdf(description: Mapping[str, object]) -> list[str]:
    """List every reason this PDF is refused; an empty list means it carries no active content."""
    keys = _names(description, "keys")
    annotations = _names(description, "annotation_subtypes")
    actions = _names(description, "action_types")
    named = _names(description, "named_actions")
    encrypted = description.get("encrypted")
    complete = description.get("walk_complete")
    if (
        keys is None
        or annotations is None
        or actions is None
        or named is None
        or not isinstance(encrypted, bool)
        or not isinstance(complete, bool)
    ):
        return [_INCOMPLETE]
    findings = [f"pdf holds /{name}" for name in DENIED_KEYS if name in keys]
    findings += [
        f"pdf has a {name} annotation" for name in DENIED_ANNOTATIONS if name in annotations
    ]
    findings += [f"pdf has a {name} action" for name in DENIED_ACTIONS if name in actions]
    if "Named" in actions and not named <= PAGE_NAVIGATION:
        findings.append("pdf has a Named action other than page navigation")
    if encrypted:
        findings.append("pdf is encrypted")
    if not complete:
        findings.append("pdf could not be fully walked")
    return findings
