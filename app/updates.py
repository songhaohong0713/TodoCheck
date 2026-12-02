"""Check GitHub Releases for a newer TodoCheck.

This is the app's only network request. It reads the public "latest
release" endpoint, compares the tag (``v1.2.3``) with ``app.__version__``
and reports a newer version; it never downloads or installs anything.
Failures (offline, no releases yet, rate limits) are logged and ignored.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

logger = logging.getLogger(__name__)

RELEASES_API = "https://api.github.com/repos/songhaohong0713/TodoCheck/releases/latest"
REPOSITORY_PATH = "/songhaohong0713/TodoCheck/"
RELEASES_PAGE = "https://github.com/songhaohong0713/TodoCheck/releases/latest"
FIRST_CHECK_DELAY_MS = 15_000
CHECK_INTERVAL_MS = 24 * 60 * 60 * 1000
REQUEST_TIMEOUT_MS = 15_000

_VERSION = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


@dataclass(frozen=True)
class Release:
    version: str
    url: str


def parse_version(text: str) -> tuple[int, int, int] | None:
    match = _VERSION.match(text.strip())
    return tuple(int(part) for part in match.groups()) if match else None  # type: ignore[return-value]


def is_trusted_release_url(url: object) -> bool:
    """Only open pages of this repository on github.com.

    The URL comes from a network response; anything else (other sites,
    other repositories, non-https, embedded credentials or ports) is
    replaced with the repository's release page.
    """
    if not isinstance(url, str):
        return False
    parsed = QUrl(url, QUrl.ParsingMode.StrictMode)
    return (
        parsed.isValid()
        and parsed.scheme() == "https"
        and parsed.host() == "github.com"
        and parsed.port() == -1
        and not parsed.userInfo()
        and parsed.path().startswith(REPOSITORY_PATH)
        and not _has_dot_segments(parsed)
    )


def _has_dot_segments(url: QUrl) -> bool:
    """Reject "." / ".." path segments, including percent-encoded ones.

    Browsers resolve them, so ``/songhaohong0713/TodoCheck/../other`` would
    pass a prefix check yet open another repository. GitHub's own release
    URLs never contain them.
    """
    decoded = url.path(QUrl.ComponentFormattingOption.FullyDecoded)
    return any(segment in (".", "..") for segment in decoded.replace("\\", "/").split("/"))


def newer_release(payload: bytes, current_version: str) -> Release | None:
    """Return the release described by ``payload`` if it beats ``current_version``."""
    try:
        data = json.loads(payload)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
        return None
    tag = data.get("tag_name")
    if not isinstance(tag, str):
        return None
    latest = parse_version(tag)
    current = parse_version(current_version)
    if latest is None or current is None or latest <= current:
        return None
    url = data.get("html_url")
    return Release(
        version=".".join(str(part) for part in latest),
        url=url if is_trusted_release_url(url) else RELEASES_PAGE,
    )


class UpdateChecker(QObject):
    """Periodically ask GitHub for the latest release."""

    update_available = Signal(object)  # Release

    def __init__(self, current_version: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.current_version = current_version
        self._network: QNetworkAccessManager | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.check_now)
        self.latest: Release | None = None

    def start(self) -> None:
        self._timer.start(FIRST_CHECK_DELAY_MS)

    def stop(self) -> None:
        self._timer.stop()

    def check_now(self) -> None:
        self._timer.start(CHECK_INTERVAL_MS)  # schedule the next check
        if self._network is None:
            self._network = QNetworkAccessManager(self)
        request = QNetworkRequest(QUrl(RELEASES_API))
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setRawHeader(b"User-Agent", f"TodoCheck/{self.current_version}".encode())
        request.setTransferTimeout(REQUEST_TIMEOUT_MS)
        reply = self._network.get(request)
        reply.finished.connect(lambda: self._finished(reply))

    def _finished(self, reply: QNetworkReply) -> None:
        try:
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            if reply.error() != QNetworkReply.NetworkError.NoError:
                logger.info("Update check failed: %s (HTTP %s)", reply.errorString(), status)
                return
            self.handle_payload(bytes(reply.readAll()))
        finally:
            reply.deleteLater()

    def handle_payload(self, payload: bytes) -> None:
        release = newer_release(payload, self.current_version)
        if release is None:
            logger.info("No newer release than %s", self.current_version)
            return
        logger.info("Newer release available: %s", release.version)
        self.latest = release
        self.update_available.emit(release)
