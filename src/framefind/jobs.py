"""Qt bridge for cancellable work. Deliver results on the GUI thread."""

import logging
from collections.abc import Callable

from PySide6.QtCore import QObject, QThread, Signal, Slot

from .scan import Control

LOG = logging.getLogger(__name__)


class Worker(QThread):
    update = Signal(object)

    def __init__(self, task: Callable, parent: QObject):
        super().__init__(parent)
        self.task = task
        self.control = Control()
        self.result = self.error = None

    def run(self):
        try:
            self.result = self.task(self.control, self.update.emit)
        except Exception as exc:
            LOG.error("worker_failed type=%s", type(exc).__name__)
            self.error = str(exc) or type(exc).__name__


class Jobs(QObject):
    def __init__(self, parent: QObject):
        super().__init__(parent)
        self.worker: Worker | None = None

    def start(self, task, finished, update=None):
        if self.worker is not None:
            raise RuntimeError("A task is already running")
        self.worker = Worker(task, self)
        self.callback = finished
        if update:
            self.worker.update.connect(update)
        self.worker.finished.connect(self._finished)
        self.worker.start()

    @Slot()
    def _finished(self):
        worker = self.worker
        self.worker = None
        callback, self.callback = self.callback, None
        worker.deleteLater()
        callback(worker.result, worker.error, worker.control.cancelled)

    def stop(self):
        if self.worker:
            self.worker.control.cancel()
            self.worker.wait()
