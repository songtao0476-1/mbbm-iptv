"""Browser-style visual chrome for the MBBM-IPTV desktop client.

This module only renders a browser-like shell: tab strip, address field and
navigation buttons. It never loads web content. Tab clicks are forwarded to the
existing MBBM pages through a signal, so no backend or service code is touched.
"""

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLineEdit, QToolButton, QVBoxLayout, QWidget
from qfluentwidgets import FluentIcon, isDarkTheme, qconfig

from utils.i18n import t

BACK_ICON = getattr(FluentIcon, "LEFT_ARROW", FluentIcon.PAGE_LEFT)
FORWARD_ICON = getattr(FluentIcon, "RIGHT_ARROW", FluentIcon.PAGE_RIGHT)


def _icon(fluent_icon, color: str = "#64748B") -> QIcon:
    """Return a QIcon from a FluentIcon, with a safe fallback."""
    try:
        return fluent_icon.icon(color=QColor(color))
    except (AttributeError, TypeError):
        try:
            return fluent_icon.icon()
        except AttributeError:
            return QIcon()


class BrowserTabButton(QToolButton):
    """A compact browser tab with an active underline and hover wash."""

    def __init__(self, key: str, text: str, parent=None):
        super().__init__(parent)
        self.key = key
        self._text = text
        self._active = False
        self._hover = False
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(30)
        self.setMinimumWidth(92)
        self.setMaximumWidth(148)
        self.setToolTip(text)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        qconfig.themeChangedFinished.connect(self.update)

    def set_active(self, active: bool):
        self._active = bool(active)
        self.setChecked(self._active)
        self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        accent = QColor("#0E5CAD")
        if self._active:
            fill = QColor(accent)
            fill.setAlpha(36 if isDarkTheme() else 24)
            underline = accent
        elif self._hover:
            fill = QColor(148, 163, 184)
            fill.setAlpha(34 if isDarkTheme() else 22)
            underline = QColor(148, 163, 184, 0)
        else:
            fill = QColor(148, 163, 184)
            fill.setAlpha(0)
            underline = QColor(148, 163, 184, 0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawRoundedRect(rect, 8, 8)
        if underline.alpha():
            pen = QPen(underline, 2)
            painter.setPen(pen)
            painter.drawLine(rect.left() + 8, rect.bottom(), rect.right() - 8, rect.bottom())
        foreground = QColor("#E2E8F0" if isDarkTheme() else "#1F2937")
        painter.setPen(foreground)
        metrics = QFontMetrics(self.font())
        label = metrics.elidedText(self._text, Qt.TextElideMode.ElideRight, rect.width() - 16)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)


class ReloadButton(QToolButton):
    """Reload glyph that spins briefly as a visual acknowledgement."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._angle = 0.0
        self._pixmap = _icon(FluentIcon.SYNC, "#64748B").pixmap(18, 18)
        self.setFixedSize(30, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(t("desktop.visual_reload"))
        self._animation = QPropertyAnimation(self, b"angle")
        self._animation.setDuration(620)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(360.0)
        qconfig.themeChangedFinished.connect(self._refresh_icon)

    def get_angle(self) -> float:
        return self._angle

    def set_angle(self, value: float):
        self._angle = float(value)
        self.update()

    angle = Property(float, get_angle, set_angle)

    def _refresh_icon(self):
        color = "#CBD5E1" if isDarkTheme() else "#64748B"
        self._pixmap = _icon(FluentIcon.SYNC, color).pixmap(18, 18)
        self.update()

    def spin(self):
        self._animation.stop()
        self._animation.start()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        center = self.rect().center()
        painter.translate(center)
        painter.rotate(self._angle)
        painter.drawPixmap(-self._pixmap.width() // 2, -self._pixmap.height() // 2, self._pixmap)


class BrowserChrome(QWidget):
    """The visual browser shell shown above the MBBM page stack."""

    tabRequested = Signal(str)
    backRequested = Signal()
    forwardRequested = Signal()
    homeRequested = Signal()
    newTabRequested = Signal()
    reloadRequested = Signal()
    pipRequested = Signal()

    def __init__(self, tabs: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self.setObjectName("browserChrome")
        self.setFixedHeight(64)
        self._tabs = {}
        self._current = tabs[0][0] if tabs else ""
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 4, 10, 6)
        root.setSpacing(2)

        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)
        tab_row = QHBoxLayout()
        tab_row.setSpacing(3)
        for key, label in tabs:
            button = BrowserTabButton(key, label, self)
            button.clicked.connect(lambda _checked=False, k=key: self.tabRequested.emit(k))
            self._tab_group.addButton(button)
            self._tabs[key] = button
            tab_row.addWidget(button)
        self.new_tab = QToolButton(self)
        self.new_tab.setFixedSize(26, 26)
        self.new_tab.setIcon(_icon(FluentIcon.ADD))
        self.new_tab.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_tab.setToolTip(t("desktop.visual_new_tab"))
        self.new_tab.clicked.connect(self.newTabRequested.emit)
        tab_row.addWidget(self.new_tab)
        tab_row.addStretch(1)
        root.addLayout(tab_row)

        nav_row = QHBoxLayout()
        nav_row.setSpacing(2)
        self.back = self._tool_button(BACK_ICON, "desktop.visual_back")
        self.forward = self._tool_button(FORWARD_ICON, "desktop.visual_forward")
        self.reload = ReloadButton(self)
        self.home = self._tool_button(FluentIcon.HOME, "desktop.visual_home")
        self.back.clicked.connect(self.backRequested.emit)
        self.forward.clicked.connect(self.forwardRequested.emit)
        self.reload.clicked.connect(self._on_reload)
        self.home.clicked.connect(self.homeRequested.emit)
        for button in (self.back, self.forward, self.reload, self.home):
            nav_row.addWidget(button)

        self.address = QLineEdit(self)
        self.address.setObjectName("mbbmAddressBar")
        self.address.setReadOnly(True)
        self.address.setFixedHeight(26)
        self.address.setText("mbbm://dashboard")
        self.address.setCursor(Qt.CursorShape.ArrowCursor)
        nav_row.addWidget(self.address, 1)

        self.search = self._tool_button(FluentIcon.SEARCH, "desktop.visual_search")
        self.search.clicked.connect(self._on_reload)
        nav_row.addWidget(self.search)
        self.pip = self._tool_button(FluentIcon.FULL_SCREEN, "desktop.visual_pip")
        self.pip.setCheckable(True)
        self.pip.clicked.connect(self.pipRequested.emit)
        nav_row.addWidget(self.pip)
        root.addLayout(nav_row)
        qconfig.themeChangedFinished.connect(self.update)

    def _tool_button(self, icon, tooltip_key: str) -> QToolButton:
        button = QToolButton(self)
        button.setFixedSize(30, 26)
        button.setIcon(_icon(icon))
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip(t(tooltip_key))
        return button

    def _on_reload(self):
        self.reload.spin()
        self.reloadRequested.emit()

    def set_current(self, key: str, label: str):
        self._current = key
        for tab_key, button in self._tabs.items():
            button.set_active(tab_key == key)
        self.address.setText(f"mbbm://{key}")

    def set_history(self, can_back: bool, can_forward: bool):
        self.back.setEnabled(can_back)
        self.forward.setEnabled(can_forward)

    def set_pip_active(self, active: bool):
        self.pip.setChecked(bool(active))

    def retranslate(self, labels: dict[str, str]):
        for key, button in self._tabs.items():
            text = labels.get(key)
            if text:
                button._text = text
                button.setToolTip(text)
                button.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        base = QColor(32, 32, 32) if isDarkTheme() else QColor(243, 244, 249)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(base)
        painter.drawRect(rect)
        line = QColor(255, 255, 255, 18) if isDarkTheme() else QColor(148, 163, 184, 70)
        painter.setPen(QPen(line, 1))
        painter.drawLine(rect.left(), rect.bottom() - 1, rect.right(), rect.bottom() - 1)

        accent = QColor(37, 99, 235)
        accent.setAlpha(40 if isDarkTheme() else 22)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent)
        painter.drawRect(0, rect.bottom() - 2, rect.width(), 2)
