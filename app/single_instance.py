"""Keep one TodoCheck process per user and let later launches wake it up."""

from __future__ import annotations

import getpass
import hashlib
import logging
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

logger = logging.getLogger(__name__)

ACTIVATE_MESSAGE = b"activate\n"


def _server_name() -> str:
    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001 - any failure just means a shared name
        user = "user"
    digest = hashlib.sha1(user.encode("utf-8")).hexdigest()[:12]
    return f"TodoCheck-{digest}"


class SingleInstance(QObject):
    """Own an exclusive lock file plus a local server for activation requests.

    The lock file decides who is the primary instance (stale locks from a crash
    are recovered by ``QLockFile``); the local server only carries "show
    yourself" pings from secondary launches.
    """

    activation_requested = Signal()

    def __init__(
        self,
        lock_path: Path,
        server_name: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = QLockFile(str(lock_path))
        self._lock.setStaleLockTime(0)
        self._server_name = server_name or _server_name()
        self._server: QLocalServer | None = None

    def acquire(self) -> bool:
        """Return True when this process became the primary instance."""
        if not self._lock.tryLock(100):
            return False
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        QLocalServer.removeServer(self._server_name)
        if not server.listen(self._server_name):
            logger.warning("Activation server unavailable: %s", server.errorString())
        else:
            server.newConnection.connect(self._accept_connections)
            self._server = server
        return True

    def notify_primary(self, timeout_ms: int = 1000) -> bool:
        """Ask the running instance to show itself."""
        socket = QLocalSocket()
        socket.connectToServer(self._server_name)
        if not socket.waitForConnected(timeout_ms):
            return False
        socket.write(ACTIVATE_MESSAGE)
        socket.flush()
        socket.waitForBytesWritten(timeout_ms)
        socket.disconnectFromServer()
        return True

    def release(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
        if self._lock.isLocked():
            self._lock.unlock()

    def _accept_connections(self) -> None:
        assert self._server is not None
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            socket.disconnected.connect(socket.deleteLater)
            socket.readyRead.connect(lambda s=socket: self._read(s))
            if socket.bytesAvailable():
                self._read(socket)

    def _read(self, socket: QLocalSocket) -> None:
        data = bytes(socket.readAll())
        if ACTIVATE_MESSAGE.strip() in data:
            self.activation_requested.emit()
