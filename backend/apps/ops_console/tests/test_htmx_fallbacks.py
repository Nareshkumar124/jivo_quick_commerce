"""Every Ops `<form hx-post>` also works as a plain POST (code audit, step 2).

Without JavaScript (or when htmx fails to load) the browser submits the form normally, so the
form needs `method="post"`, an `action` and a CSRF token (htmx sends the token from the body's
`hx-headers`; a plain POST only has the hidden input). The views answer a plain POST with a
redirect back and a Django message (`apps.ops_console.responses`).
"""

import re
from pathlib import Path

from django.conf import settings

FORM_TAG = re.compile(r"<form\b[^>]*\bhx-post=", re.S)


def _templates() -> list[Path]:
    root = Path(settings.BASE_DIR) / "templates" / "ops"
    return sorted(root.rglob("*.html"))


def _form_body(text: str, start: int) -> tuple[str, str]:
    """The opening tag and the body up to `</form>` of the form starting at `start`."""
    tag_end = text.index(">", start)
    close = text.index("</form>", tag_end)
    return text[start : tag_end + 1], text[tag_end + 1 : close]


def test_every_hx_post_form_has_a_plain_post_fallback():
    missing = []
    checked = 0
    for path in _templates():
        text = path.read_text(encoding="utf-8")
        for match in FORM_TAG.finditer(text):
            tag, body = _form_body(text, match.start())
            checked += 1
            line = text.count("\n", 0, match.start()) + 1
            where = f"{path.name}:{line}"
            if 'method="post"' not in tag or "action=" not in tag:
                missing.append(f"{where} method/action")
            if "{% csrf_token %}" not in body:
                missing.append(f"{where} csrf_token")
    assert checked >= 20  # the scan found the forms (there are 20+)
    assert not missing, missing
