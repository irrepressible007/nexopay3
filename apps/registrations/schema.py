"""
The registration form an admin builds (Event.registration_form) and the answers people give.

Stored as JSON, so the builder can change freely without database migrations:

    {"version": 1,
     "title": {"en": "...", "bn": "..."}, "description": {"en": "...", "bn": "..."},
     "questions": [
        {"id": "q_3f9a1c2e", "type": "multiple_choice",
         "label": {"en": "T-shirt size", "bn": "টি-শার্টের মাপ"}, "help": {"en": "", "bn": ""},
         "required": true, "for_options": [],          # [] = every option; else ticket type ids
         "options": [{"id": "o_51b2c0aa", "label": {"en": "M", "bn": ""}}], "other": false},
     ]}

A question's id never changes once made, so renaming a question keeps its answers together,
and every registration stores the questions it was shown so exports stay right after edits.
Everything here is plain text: templates escape it, nothing is rendered as HTML.
"""
import json
import re
import secrets
from datetime import date, time

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.core.security import check_document
from apps.core.utils import normalize_phone

TYPES = {
    "short_text": gettext_lazy("Short answer"),
    "paragraph": gettext_lazy("Paragraph"),
    "multiple_choice": gettext_lazy("Multiple choice"),
    "checkboxes": gettext_lazy("Checkboxes"),
    "dropdown": gettext_lazy("Dropdown"),
    "date": gettext_lazy("Date"),
    "time": gettext_lazy("Time"),
    "linear_scale": gettext_lazy("Linear scale"),
    "file": gettext_lazy("File upload"),
    "section": gettext_lazy("Title and description"),
}
CHOICE_TYPES = ("multiple_choice", "checkboxes", "dropdown")
VALIDATIONS = {
    "": gettext_lazy("Any text"),
    "email": gettext_lazy("Email address"),
    "phone": gettext_lazy("Mobile number"),
    "number": gettext_lazy("Number"),
    "url": gettext_lazy("Link (URL)"),
}
FILE_KINDS = {"image": ("jpg", "jpeg", "png", "webp"), "pdf": ("pdf",)}
FILE_SIZES = (1, 2, 5, 10)
OTHER = "__other__"  # the value of a choice question's "Other: ____" option

MAX_QUESTIONS = 100
MAX_OPTIONS = 60
_ID = re.compile(r"^[a-z][a-z0-9_]{2,23}$")
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_NUMBER = re.compile(r"^-?\d+(\.\d+)?$")


def _new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(4)}"


def _pair(value, limit: int) -> dict:
    """A {"en": ..., "bn": ...} pair of plain strings."""
    if isinstance(value, str):
        value = {"en": value}
    if not isinstance(value, dict):
        value = {}
    return {code: str(value.get(code) or "").strip()[:limit] for code in ("en", "bn")}


def _lang(lang=None) -> str:
    return "bn" if (lang or get_language() or "en").startswith("bn") else "en"


def tr(pair, lang=None) -> str:
    """A form text in the visitor's language, falling back to the other one."""
    if not isinstance(pair, dict):
        return str(pair or "")
    code = _lang(lang)
    return pair.get(code) or pair.get("en") or pair.get("bn") or ""


def _ids(values) -> list[int]:
    out = []
    for v in values or []:
        try:
            out.append(int(v))
        except (TypeError, ValueError):
            continue
    return sorted(set(out))


def normalize_form(raw, *, option_ids=None, strict=True) -> dict:
    """Check and tidy what the builder sent. Raises ValidationError listing every problem
    (unless `strict` is off: then an unfinished form is tidied and kept as it is)."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "{}")
        except ValueError:
            raw = {}
    if not isinstance(raw, dict):
        raw = {}
    errors, questions, seen = [], [], set()
    for q in (raw.get("questions") or [])[:MAX_QUESTIONS]:
        if not isinstance(q, dict):
            continue
        qtype = q.get("type") if q.get("type") in TYPES else "short_text"
        qid = q.get("id")
        if not (isinstance(qid, str) and _ID.match(qid)) or qid in seen:
            qid = _new_id("q")
        label, help_text = _pair(q.get("label"), 300), _pair(q.get("help"), 1000)
        for_options = _ids(q.get("for_options"))
        if option_ids is not None:
            for_options = [i for i in for_options if i in option_ids]
        item = {"id": qid, "type": qtype, "label": label, "help": help_text, "for_options": for_options}
        number = len(questions) + 1

        if qtype == "section":
            if not any(label.values()) and not any(help_text.values()):
                continue  # an empty title block adds nothing
        else:
            if not any(label.values()):
                errors.append(_("Question %(n)s has no question text.") % {"n": number})
            item["required"] = bool(q.get("required"))

        if qtype in CHOICE_TYPES:
            options, used = [], set()
            for o in (q.get("options") or [])[:MAX_OPTIONS]:
                if isinstance(o, str):
                    o = {"label": o}
                if not isinstance(o, dict):
                    continue
                olabel = _pair(o.get("label"), 200)
                if not any(olabel.values()):
                    continue
                oid = o.get("id")
                if not (isinstance(oid, str) and _ID.match(oid)) or oid in used:
                    oid = _new_id("o")
                used.add(oid)
                options.append({"id": oid, "label": olabel})
            if not options:
                errors.append(_("Question %(n)s (“%(q)s”) needs at least one option.")
                              % {"n": number, "q": tr(label) or TYPES[qtype]})
            item["options"] = options
            if qtype != "dropdown":
                item["other"] = bool(q.get("other"))
        elif qtype == "short_text":
            item["validation"] = q.get("validation") if q.get("validation") in VALIDATIONS else ""
        elif qtype == "linear_scale":
            scale = q.get("scale") if isinstance(q.get("scale"), dict) else {}
            try:
                high = min(max(int(scale.get("max") or 5), 2), 10)
            except (TypeError, ValueError):
                high = 5
            item["scale"] = {
                "min": 0 if str(scale.get("min")) == "0" else 1, "max": high,
                "min_label": _pair(scale.get("min_label"), 60), "max_label": _pair(scale.get("max_label"), 60),
            }
        elif qtype == "file":
            spec = q.get("file") if isinstance(q.get("file"), dict) else {}
            kinds = [k for k in FILE_KINDS if k in (spec.get("kinds") or [])] or list(FILE_KINDS)
            try:
                max_mb = int(spec.get("max_mb") or 5)
            except (TypeError, ValueError):
                max_mb = 5
            item["file"] = {"kinds": kinds, "max_mb": max_mb if max_mb in FILE_SIZES else 5}
        seen.add(qid)
        questions.append(item)
    if errors and strict:
        raise ValidationError(errors)
    return {
        "version": 1,
        "title": _pair(raw.get("title"), 200),
        "description": _pair(raw.get("description"), 2000),
        "questions": questions,
    }


def questions_of(form) -> list[dict]:
    return list((form or {}).get("questions") or []) if isinstance(form, dict) else []


def applies(question: dict, option_id) -> bool:
    """A question limited to some options is only asked of people who chose one of them."""
    limited = question.get("for_options") or []
    return not limited or (option_id is not None and int(option_id) in limited)


def remap_options(form: dict, mapping: dict) -> dict:
    """The same form with its "only for these options" ids swapped (used when an event is copied)."""
    form = json.loads(json.dumps(form or {}))
    for q in questions_of(form):
        q["for_options"] = sorted({mapping[i] for i in q.get("for_options") or [] if i in mapping})
    return form


def accept_attr(question: dict) -> str:
    exts = [e for k in question.get("file", {}).get("kinds", FILE_KINDS) for e in FILE_KINDS.get(k, ())]
    return ",".join("." + e for e in exts)


# --- answers --------------------------------------------------------------------------------

def _getlist(data, key) -> list:
    if hasattr(data, "getlist"):
        return data.getlist(key)
    value = data.get(key)
    return value if isinstance(value, list) else ([] if value is None else [value])


def _other_text(data, key) -> str:
    text = str(data.get(f"{key}_other") or "").strip()[:300]
    if not text:
        raise ValidationError(_("Please fill in your “Other” answer."))
    return text


def _clean_one(q: dict, data, files):
    key, qtype = f"q_{q['id']}", q["type"]
    if qtype == "file":
        upload = files.get(key) if files else None
        if not upload:
            return None
        spec = q.get("file") or {}
        allowed = tuple(e for k in spec.get("kinds", FILE_KINDS) for e in FILE_KINDS.get(k, ()))
        check_document(upload, max_mb=spec.get("max_mb", 5), allowed=allowed)
        return upload
    if qtype == "checkboxes":
        picked = set(_getlist(data, key))
        ids = [o["id"] for o in q.get("options", [])]
        unknown = picked - set(ids) - ({OTHER} if q.get("other") else set())
        if unknown:
            raise ValidationError(_("Choose from the options given."))
        value = [i for i in ids if i in picked]
        if q.get("other") and OTHER in picked:
            value.append({"other": _other_text(data, key)})
        return value
    raw = str(data.get(key) or "").strip()
    if not raw:
        return None
    if qtype in ("multiple_choice", "dropdown"):
        if raw == OTHER and q.get("other"):
            return {"other": _other_text(data, key)}
        if raw not in {o["id"] for o in q.get("options", [])}:
            raise ValidationError(_("Choose from the options given."))
        return raw
    if qtype == "date":
        try:
            return date.fromisoformat(raw.translate(_BN_DIGITS)).isoformat()
        except ValueError:
            raise ValidationError(_("Enter a valid date."))
    if qtype == "time":
        try:
            return time.fromisoformat(raw.translate(_BN_DIGITS)).strftime("%H:%M")
        except ValueError:
            raise ValidationError(_("Enter a valid time."))
    if qtype == "linear_scale":
        scale = q.get("scale") or {"min": 1, "max": 5}
        try:
            value = int(raw.translate(_BN_DIGITS))
        except ValueError:
            value = None
        if value is None or not scale["min"] <= value <= scale["max"]:
            raise ValidationError(_("Choose a value on the scale."))
        return value
    if qtype == "paragraph":
        return raw[:5000]
    # short answer, with the check the admin picked
    raw = raw[:500]
    check = q.get("validation") or ""
    if check == "email":
        validate_email(raw)
        return raw.lower()
    if check == "phone":
        return normalize_phone(raw)
    if check == "number":
        number = raw.translate(_BN_DIGITS).replace(",", "")
        if not _NUMBER.match(number):
            raise ValidationError(_("Enter a number."))
        return number
    if check == "url":
        url = raw if re.match(r"^https?://", raw, re.I) else "https://" + raw
        try:
            URLValidator(schemes=["http", "https"])(url)
        except ValidationError:
            raise ValidationError(_("Enter a valid link, e.g. https://example.com"))
        return url
    return raw


def clean_answers(questions, option_id, data, files=None):
    """Check every question that applies to the chosen option.

    Returns (answers, uploads, errors): answers {question id: value}, uploads {question id:
    UploadedFile} still to be stored, errors {question id: message}."""
    answers, uploads, errors = {}, {}, {}
    for q in questions:
        if q["type"] == "section" or not applies(q, option_id):
            continue
        try:
            value = _clean_one(q, data, files)
        except ValidationError as exc:
            errors[q["id"]] = exc.messages[0]
            continue
        if value in (None, "", []):
            if q.get("required"):
                errors[q["id"]] = _("This question is required.")
            continue
        (uploads if q["type"] == "file" else answers)[q["id"]] = value
    return answers, uploads, errors


def answer_text(q: dict, value, lang=None) -> str:
    """An answer as readable text (pages, emails, CSV)."""
    if value in (None, "", []):
        return ""
    qtype = q.get("type")
    if qtype in CHOICE_TYPES:
        labels = {o["id"]: tr(o["label"], lang) for o in q.get("options", [])}
        parts = []
        for v in value if isinstance(value, list) else [value]:
            if isinstance(v, dict):
                parts.append(f"{_('Other')}: {v.get('other', '')}")
            else:
                parts.append(labels.get(v, str(v)))
        return ", ".join(parts)
    if qtype == "file":
        return value.get("name", "") if isinstance(value, dict) else str(value)
    if qtype == "short_text" and q.get("validation") == "phone" and str(value).startswith("+880"):
        return str(value)[3:]  # +8801712345678 → 01712345678, as people write it
    return str(value)


def answer_columns(registrations) -> list[dict]:
    """One column per question for a list of registrations: each event's current form in order,
    then questions only older registrations were asked (deleted since)."""
    columns = {}
    events = {}
    for r in registrations:
        events.setdefault(r.event_id, r.event)
    for event in events.values():
        for q in questions_of(event.registration_form):
            if q["type"] != "section":
                columns.setdefault(q["id"], q)
    for r in registrations:
        for q in r.questions or []:
            if q.get("type") != "section" and q.get("id"):
                columns.setdefault(q["id"], q)
    return list(columns.values())


def answer_cell(registration, column, lang=None, file_url=None) -> str:
    """One CSV cell: the answer to `column` in the wording this person saw."""
    value = (registration.answers or {}).get(column["id"])
    if value in (None, "", []):
        return ""
    asked = next((q for q in registration.questions or [] if q.get("id") == column["id"]), column)
    if asked.get("type") == "file" and file_url:
        return file_url(registration, column["id"])
    return answer_text(asked, value, lang)


def answer_rows(questions, answers, lang=None) -> list[dict]:
    """[{question, label, text, value}] for the questions that were answered, in form order."""
    rows = []
    for q in questions or []:
        if q.get("type") == "section" or q["id"] not in (answers or {}):
            continue
        value = answers[q["id"]]
        rows.append({"question": q, "label": tr(q.get("label"), lang), "text": answer_text(q, value, lang),
                     "value": value, "is_file": q.get("type") == "file"})
    return rows
