"""Live desktop preview inside the MBBM browser-style desktop client.

The preview samples the primary screen with QScreen.grabWindow() and renders a
scaled copy. It pauses when hidden or when the user stops it, and degrades to a
clear permission hint when the platform refuses screen capture.
"""

from PySide6.QtCore import Property, QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QToolButton, QVBoxLayout, QWidget
from qfluentwidgets import CardWidget, CaptionLabel, FluentIcon, PrimaryPushButton, PushButton, isDarkTheme, qconfig

from utils.i18n import t


class LiveBadge(QWidget):
    """Small pulsing 'LIVE' indicator with a Qt-native animation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase = 0.0
        self.setFixedSize(74, 24)
        self._animation = QPropertyAnimation(self, b"phase")
        self._animation.setDuration(1400)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setLoopCount(-1)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._animation.start()

    def get_phase(self) -> float:
        return self._phase

    def set_phase(self, value: float):
        self._phase = float(value)
        self.update()

    phase = Property(float, get_phase, set_phase)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        base = QColor(239, 68, 68)
        base.setAlpha(42)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(base)
        painter.drawRoundedRect(rect, 11, 11)
        glow = 0.35 + 0.65 * abs(self._phase * 2 - 1)
        dot = QColor(239, 68, 68)
        dot.setAlpha(int(120 + glow * 135))
        painter.setBrush(dot)
        painter.drawEllipse(rect.left() + 9, rect.center().y() - 4, 8, 8)
        painter.setPen(QColor("#FCA5A5" if isDarkTheme() else "#991B1B"))
        painter.drawText(rect.adjusted(22, 0, -4, 0), Qt.AlignmentFlag.AlignVCenter, "LIVE")


class DesktopPreviewWidget(QWidget):
    """Scaled, periodically refreshed view of the primary screen."""

    frameCaptured = Signal(QPixmap)

    def __init__(self, parent=None, interval_ms: int = 600):
        super().__init__(parent)
        self._interval = max(200, int(interval_ms))
        self._running = False
        self._keep_capturing = False
        self._failed = False
        self._pixmap = QPixmap()
        self._timer = QTimer(self)
        self._timer.setInterval(self._interval)
        self._timer.timeout.connect(self._grab)

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(280)

        self._stage = QWidget(self)
        self._stage.setObjectName("desktopPreviewStage")
        self._stage.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        stage_layout = QVBoxLayout(self._stage)
        stage_layout.setContentsMargins(0, 0, 0, 0)

        self._image = QLabel(self._stage)
        self._image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image.setMinimumHeight(240)
        self._image.setScaledContents(False)
        self._image.setText(t("desktop.preview_placeholder"))
        self._image.setWordWrap(True)
        stage_layout.addWidget(self._image)

        self._badge = LiveBadge(self._stage)
        self._badge.move(12, 12)
        self._badge.hide()

        self._status = CaptionLabel(t("desktop.preview_stopped"), self)
        self._toggle = PrimaryPushButton(FluentIcon.PLAY, t("desktop.preview_start"), self)
        self._toggle.setFixedWidth(120)
        self._toggle.clicked.connect(self.toggle)
        self._refresh = PushButton(FluentIcon.SYNC, t("desktop.preview_refresh"), self)
        self._refresh.setFixedWidth(110)
        self._refresh.clicked.connect(self._grab)

        controls = QHBoxLayout()
        controls.addWidget(self._status, 1)
        controls.addWidget(self._refresh)
        controls.addWidget(self._toggle)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)
        root.addWidget(self._stage, 1)
        root.addLayout(controls)
        qconfig.themeChangedFinished.connect(self._refresh_placeholder)

    def showEvent(self, event):
        super().showEvent(event)
        if self._running and not self._timer.isActive():
            self._timer.start()
            self._grab()

    def hideEvent(self, event):
        super().hideEvent(event)
        if not self._keep_capturing:
            self._timer.stop()

    def set_keep_capturing(self, keep: bool):
        """Keep sampling while the page is hidden (used by the PiP window)."""
        self._keep_capturing = bool(keep)
        if self._keep_capturing and self._running and not self._timer.isActive():
            self._timer.start()

    def toggle(self):
        if self._running:
            self._running = False
            self._timer.stop()
            self._toggle.setIcon(FluentIcon.PLAY)
            self._toggle.setText(t("desktop.preview_start"))
            self._status.setText(t("desktop.preview_stopped"))
            self._badge.hide()
            return
        self._running = True
        self._grab()
        if not self._timer.isActive():
            self._timer.start()
        self._toggle.setIcon(FluentIcon.PAUSE)
        self._toggle.setText(t("desktop.preview_pause"))
        self._status.setText(
            t("desktop.preview_live").format(interval=self._interval / 1000)
        )
        self._badge.setVisible(not self._failed)

    def _refresh_placeholder(self):
        if self._failed or self._pixmap.isNull():
            self._image.setStyleSheet(
                f"color: {'#94A3B8' if isDarkTheme() else '#64748B'};"
            )

    def retranslate(self):
        if self._failed:
            self._image.setText(t("desktop.preview_permission_hint"))
        elif self._pixmap.isNull():
            self._image.setText(t("desktop.preview_placeholder"))
        self._refresh.setText(t("desktop.preview_refresh"))
        self._toggle.setText(t("desktop.preview_pause" if self._running else "desktop.preview_start"))
        if self._running:
            self._status.setText(t("desktop.preview_live").format(interval=self._interval / 1000))
        else:
            self._status.setText(t("desktop.preview_stopped"))

    def _grab(self):
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            self._show_failure()
            return
        try:
            captured = screen.grabWindow(0)
        except (RuntimeError, TypeError):
            captured = QPixmap()
        if captured.isNull():
            self._show_failure()
            return
        self._failed = False
        self._pixmap = captured
        self._badge.setVisible(self._running)
        self.frameCaptured.emit(captured)
        self._render()

    def _show_failure(self):
        self._failed = True
        self._badge.hide()
        self._image.setText(t("desktop.preview_permission_hint"))
        self._refresh_placeholder()
        self._status.setText(t("desktop.preview_unavailable"))

    def _render(self):
        available = self._image.size()
        if available.width() < 2 or available.height() < 2:
            return
        scaled = self._pixmap.scaled(
            available,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._image.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self._pixmap.isNull():
            self._render()


class DesktopPipWindow(QWidget):
    """Small always-on-top window that mirrors frames from the preview page."""

    hidden = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setFixedSize(360, 232)
        self.setWindowTitle(t("desktop.pip_title"))
        self._drag_origin = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        self._title = CaptionLabel(t("desktop.pip_title"), self)
        self._close = QToolButton(self)
        self._close.setText("×")
        self._close.setFixedSize(22, 22)
        self._close.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close.setToolTip(t("desktop.pip_close"))
        self._close.clicked.connect(self.hide)
        bar.addWidget(self._title, 1)
        bar.addWidget(self._close)
        root.addLayout(bar)

        self._image = QLabel(self)
        self._image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image.setScaledContents(False)
        self._image.setMinimumHeight(176)
        self._image.setText(t("desktop.preview_placeholder"))
        self._image.setStyleSheet("border-radius: 8px;")
        root.addWidget(self._image, 1)

    def setFrame(self, pixmap: QPixmap):
        if pixmap.isNull():
            return
        frame = QPixmap(pixmap)
        screen = QGuiApplication.primaryScreen()
        if screen and self.isVisible():
            # Blank out this window's own region so the preview does not grow an
            # infinite recursive mirror of itself.
            origin = self.mapToGlobal(QPoint(0, 0)) - screen.geometry().topLeft()
            painter = QPainter(frame)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            painter.setOpacity(0.9)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(15, 23, 42))
            painter.drawRoundedRect(origin.x(), origin.y(), self.width(), self.height(), 10, 10)
            painter.end()
        scaled = frame.scaled(
            self._image.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._image.setPixmap(scaled)

    def retranslate(self):
        self._title.setText(t("desktop.pip_title"))
        self._close.setToolTip(t("desktop.pip_close"))
        if self._image.pixmap() is None:
            self._image.setText(t("desktop.preview_placeholder"))

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            if not self._close.geometry().contains(event.position().toPoint()):
                self._drag_origin = event.globalPosition().toPoint() - self.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drag_origin is not None:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._drag_origin = None
        super().mouseReleaseEvent(event)

    def hideEvent(self, event):
        super().hideEvent(event)
        self.hidden.emit()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        color = QColor(32, 32, 32) if isDarkTheme() else QColor(248, 250, 252)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(rect, 10, 10)
        border = QColor(255, 255, 255, 40) if isDarkTheme() else QColor(148, 163, 184, 90)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(border, 1))
        painter.drawRoundedRect(rect, 10, 10)


class DesktopPreviewPage(QWidget):
    """Page hosting the live desktop preview and its explanatory card."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("desktopPreviewPage")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)

        self.preview = DesktopPreviewWidget(self)
        root.addWidget(self.preview, 1)

        hint_card = CardWidget(self)
        hint_layout = QVBoxLayout(hint_card)
        hint_layout.setContentsMargins(18, 14, 18, 14)
        hint_layout.setSpacing(6)
        self.hint_title = CaptionLabel(t("desktop.preview_title"), hint_card)
        self.hint_body = CaptionLabel(t("desktop.preview_body"), hint_card)
        self.hint_body.setWordWrap(True)
        hint_layout.addWidget(self.hint_title)
        hint_layout.addWidget(self.hint_body)
        root.addWidget(hint_card)

    def retranslate(self):
        self.preview.retranslate()
        self.hint_title.setText(t("desktop.preview_title"))
        self.hint_body.setText(t("desktop.preview_body"))
