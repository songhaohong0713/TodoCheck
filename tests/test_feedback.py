import getpass
from pathlib import Path

from PySide6.QtCore import QUrl, QUrlQuery

from app.feedback import BUG_TEMPLATE, feedback_url, system_description

TEMPLATES = Path(__file__).resolve().parents[1] / ".github" / "ISSUE_TEMPLATE"


def test_feedback_url_targets_this_repository_with_prefilled_fields():
    url = feedback_url("0.2.0", "macOS 15.1 (arm64)")
    assert url.scheme() == "https"
    assert url.host() == "github.com"
    assert url.path() == "/songhaohong0713/TodoCheck/issues/new"
    query = QUrlQuery(url)
    assert query.queryItemValue("template") == BUG_TEMPLATE
    assert query.queryItemValue("version") == "0.2.0"
    decoded = QUrl.ComponentFormattingOption.FullyDecoded
    assert query.queryItemValue("os", decoded) == "macOS 15.1 (arm64)"


def test_prefilled_field_ids_exist_in_the_issue_form():
    form = (TEMPLATES / BUG_TEMPLATE).read_text(encoding="utf-8")
    for field in ("version", "os"):
        assert f"id: {field}" in form


def test_feedback_url_contains_nothing_personal():
    text = feedback_url("0.2.0").toString()
    user = getpass.getuser()
    if len(user) > 2:
        assert user not in text
    assert "todocheck.log" not in text.lower()


def test_system_description_is_short_and_readable():
    description = system_description()
    assert description and "(" in description and len(description) < 120
