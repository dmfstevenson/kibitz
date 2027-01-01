import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

import pytest
from PySide6.QtGui import QGuiApplication


@pytest.fixture(scope="session")
def qt():
    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture
def pump(qt):
    """Run the event loop until the condition holds. Returns whether it did."""
    def run(condition=lambda: False, seconds=10.0):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            qt.processEvents()
            if condition():
                return True
            time.sleep(0.005)
        return False
    return run
