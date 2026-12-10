import json

from django import forms
from django.utils.translation import gettext as _

from .schema import FILE_SIZES, TYPES, VALIDATIONS

# Ready-made questions most Bangladeshi events ask, offered in the builder's "Common questions" menu.
PRESETS = [
    {"type": "short_text", "label": {"en": "Institution / school", "bn": "শিক্ষাপ্রতিষ্ঠান"}, "required": True},
    {"type": "short_text", "label": {"en": "Class / year", "bn": "শ্রেণি / বর্ষ"}},
    {"type": "date", "label": {"en": "Date of birth", "bn": "জন্ম তারিখ"}},
    {"type": "multiple_choice", "label": {"en": "Gender", "bn": "লিঙ্গ"},
     "options": [{"label": {"en": "Female", "bn": "নারী"}}, {"label": {"en": "Male", "bn": "পুরুষ"}},
                 {"label": {"en": "Prefer not to say", "bn": "বলতে চাই না"}}]},
    {"type": "dropdown", "label": {"en": "T-shirt size", "bn": "টি-শার্টের মাপ"}, "required": True,
     "options": [{"label": {"en": s, "bn": ""}} for s in ("S", "M", "L", "XL", "XXL")]},
    {"type": "short_text", "label": {"en": "Emergency contact number", "bn": "জরুরি যোগাযোগের নম্বর"},
     "validation": "phone"},
    {"type": "file", "label": {"en": "Student ID card", "bn": "স্টুডেন্ট আইডি কার্ড"},
     "file": {"kinds": ["image", "pdf"], "max_mb": 5}},
    {"type": "multiple_choice", "label": {"en": "How did you hear about this event?", "bn": "ইভেন্টটির কথা কীভাবে জানলেন?"},
     "options": [{"label": {"en": "Facebook", "bn": "ফেসবুক"}}, {"label": {"en": "A friend", "bn": "বন্ধুর কাছে"}},
                 {"label": {"en": "My institution", "bn": "আমার প্রতিষ্ঠান"}}], "other": True},
]


def builder_texts() -> dict:
    """The builder's own wording, in the admin's language."""
    return {
        "form_title": _("Form title"), "form_description": _("Form description"),
        "title_placeholder": _("Registration"), "question": _("Question"), "untitled": _("Untitled question"),
        "description": _("Description (optional)"), "section_title": _("Title"),
        "option": _("Option"), "add_option": _("Add option"), "or": _("or"), "add_other": _("add “Other”"),
        "other": _("Other…"), "remove": _("Remove"), "required": _("Required"),
        "duplicate": _("Duplicate"), "delete": _("Delete"), "move_up": _("Move up"), "move_down": _("Move down"),
        "drag": _("Drag to move"), "add_question": _("Add question"), "add_title": _("Add title and description"),
        "common": _("Common questions"), "deleted": _("Question deleted."), "undo": _("Undo"),
        "short_answer": _("Short answer text"), "long_answer": _("Long answer text"),
        "validation": _("Answer must be"), "scale_to": _("to"), "label_optional": _("Label (optional)"),
        "allow": _("Allow"), "images": _("Images (JPG, PNG, WebP)"), "pdf": _("PDF"), "max_size": _("Maximum size"),
        "add_file": _("Add file"), "day_month_year": _("Day, month, year"), "time_hint": _("Time"),
        "ask": _("Ask"), "everyone": _("Everyone"), "only_for": _("Only for: %s"),
        "save_first": _("Save the event once to ask some questions only for certain options."),
        "options_note": _("Options are this event's ticket types: each has its own price and number of places."),
        "always_asked": _("Always asked"), "name": _("Full name"), "phone": _("Mobile number"), "email": _("Email"),
        "always_note": _("Filled in from the person's account. Their pass and updates go to this email."),
        "empty": _("No questions yet. Add your own, or start from a common one."),
        "questions_one": _("1 question"), "questions_many": _("%s questions"),
        "editing_en": "English", "editing_bn": "বাংলা",
        "bn_note": _("Typing the Bangla version. Anything left empty shows the English text to visitors."),
        "preview": _("Open the form"), "preview_note": _("Shows the last saved version."),
        "off": _("This event sells tickets, so this form isn't shown. To use it, set “How people join” to "
                 "“Registration form” on the Basics tab."),
        "switch_on": _("Use the registration form"),
        "needs_text": _("Add the question text."), "needs_options": _("Add at least one option."),
    }


class FormBuilderWidget(forms.Widget):
    """The Google Forms-style builder. The value is the form as JSON in a hidden textarea."""

    template_name = "registrations/admin/form_builder.html"

    class Media:
        js = ("js/form-builder.js",)
        css = {"all": ("css/form-builder.css",)}

    def __init__(self, attrs=None):
        super().__init__(attrs)
        self.options = []  # [{"id": ticket type id, "name": ...}] once the event is saved
        self.preview_url = ""

    def format_value(self, value):
        if value is None or value == "":
            return "{}"
        return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)

    def value_from_datadict(self, data, files, name):
        return data.get(name)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["config"] = {
            "options": self.options,
            "preview": self.preview_url,
            "types": [{"value": k, "label": str(v)} for k, v in TYPES.items()],
            "validations": [{"value": k, "label": str(v)} for k, v in VALIDATIONS.items()],
            "sizes": list(FILE_SIZES),
            "presets": PRESETS,
            "i18n": builder_texts(),
        }
        context["config_id"] = f"{context['widget']['attrs'].get('id', name)}_config"
        return context
