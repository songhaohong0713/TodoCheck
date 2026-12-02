"""Build the "report a problem" link to a prefilled GitHub issue form.

Only the app version and a coarse OS description are included; nothing
personal (no log contents, no paths that contain the user name).
"""

from __future__ import annotations

from PySide6.QtCore import QSysInfo, QUrl, QUrlQuery

NEW_ISSUE_URL = "https://github.com/songhaohong0713/TodoCheck/issues/new"
BUG_TEMPLATE = "bug_report.yml"


def system_description() -> str:
    return f"{QSysInfo.prettyProductName()} ({QSysInfo.currentCpuArchitecture()})"


def feedback_url(version: str, system: str | None = None) -> QUrl:
    """Issue-form URL with the version and OS fields filled in."""
    query = QUrlQuery()
    query.addQueryItem("template", BUG_TEMPLATE)
    query.addQueryItem("version", version)
    query.addQueryItem("os", system if system is not None else system_description())
    url = QUrl(NEW_ISSUE_URL)
    url.setQuery(query)
    return url
