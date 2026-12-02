import uuid

from PySide6.QtCore import QCoreApplication, QElapsedTimer

from app.single_instance import SingleInstance


def _wait_until(predicate, timeout_ms=2000):
    timer = QElapsedTimer()
    timer.start()
    while not predicate() and timer.elapsed() < timeout_ms:
        QCoreApplication.processEvents()
    return predicate()


def test_second_instance_is_refused_and_activates_primary(qapp, tmp_path):
    name = f"TodoCheckTest-{uuid.uuid4().hex[:8]}"
    primary = SingleInstance(tmp_path / "app.lock", server_name=name)
    secondary = SingleInstance(tmp_path / "app.lock", server_name=name)
    activations = []
    primary.activation_requested.connect(lambda: activations.append(True))
    try:
        assert primary.acquire()
        assert not secondary.acquire()
        assert secondary.notify_primary()
        assert _wait_until(lambda: activations)
    finally:
        primary.release()
        secondary.release()


def test_lock_is_available_after_release(qapp, tmp_path):
    name = f"TodoCheckTest-{uuid.uuid4().hex[:8]}"
    first = SingleInstance(tmp_path / "app.lock", server_name=name)
    assert first.acquire()
    first.release()
    second = SingleInstance(tmp_path / "app.lock", server_name=name)
    try:
        assert second.acquire()
    finally:
        second.release()


def test_notify_without_primary_fails_fast(qapp, tmp_path):
    lonely = SingleInstance(tmp_path / "app.lock", server_name=f"TodoCheckTest-{uuid.uuid4().hex[:8]}")
    assert not lonely.notify_primary(timeout_ms=200)
