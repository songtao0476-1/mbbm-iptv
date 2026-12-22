"""Browser-style visual effects for the MBBM-IPTV desktop client.

The effects are intentionally implemented with QPainter / Qt animations rather
than a web engine: they add motion, depth and scroll-driven reveals without
introducing a second rendering stack or changing the original page geometry.

Three levels are supported through QSettings ``appearance/visual_effects``:

* ``full`` - ambient particles, all transitions and the player visualizer
* ``lite`` - static ambience plus short transitions, no particle loop
* ``off``  - everything is inert (the widgets simply paint nothing)
"""

import math
import random

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPoint,
    QPropertyAnimation,
    QRectF,
    QSettings,
    QTimer,
    Qt,
    Property,
)
from PySide6.QtGui import (
    QColor,
    QGraphicsOpacityEffect,
    QPainter,
    QPen,
    QPointF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    CardWidget,
    FluentIcon,
    PrimaryPushButton,
    RadioButton,
    StrongBodyLabel,
    isDarkTheme,
    qconfig,
)

from desktop_ui.widgets import apply_dialog_theme, localize_dialog_buttons
from utils.i18n import t

EFFECTS_SETTING = "appearance/visual_effects"
LEVELS = ("full", "lite", "off")


def effects_level() -> str:
    """Return the configured effect level, normalising unknown values."""
    value = str(QSettings().value(EFFECTS_SETTING, "full") or "full").lower()
    return value if value in LEVELS else "full"


def effects_active() -> bool:
    return effects_level() != "off"


class AmbientCanvas(QWidget):
    """A low-cost drifting-gradient / particle layer behind a page.

    The canvas is a transparent child of the page, so it never takes focus or
    mouse events and never changes the existing layouts. It pauses itself when
    the host page is hidden and respects the configured effect level.
    """

    def __init__(self, page: QWidget, accent: str = "#2563EB"):
        super().__init__(page)
        self._page = page
        self._accent = QColor(accent)
        self._time = 0.0
        self._random = random.Random(20261206)
        self._particles = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAutoFillBackground(False)
        self._seed_particles()
        page.installEventFilter(self)
        qconfig.themeChangedFinished.connect(self.update)

    def eventFilter(self, watched, event):
        if watched is self._page and event.type() == QEvent.Type.Resize:
            self.setGeometry(self._page.rect())
            self._seed_particles()
            self.lower()
        return False

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer.stop()

    def set_accent(self, accent: str):
        self._accent = QColor(accent)
        self.update()

    def _seed_particles(self):
        width = max(1, self.width())
        height = max(1, self.height())
        self._particles = []
        for _ in range(34):
            color = self._accent if self._random.random() < 0.55 else QColor("#22D3EE")
            self._particles.append({
                "x": self._random.random(),
                "y": self._random.random(),
                "r": self._random.uniform(0.9, 2.4),
                "speed": self._random.uniform(0.25, 0.8),
                "drift": self._random.uniform(0.3, 1.0),
                "phase": self._random.uniform(0, math.tau),
                "alpha": self._random.randint(26, 72),
                "color": (color.red(), color.green(), color.blue()),
            })

    def _sync_timer(self):
        level = effects_level()
        if level == "off" or not self.isVisible():
            self._timer.stop()
            self.update()
            return
        self._timer.setInterval(45 if level == "full" else 160)
        if not self._timer.isActive():
            self._timer.start()

    def _tick(self):
        if effects_level() == "off" or not self.isVisible():
            self._timer.stop()
            return
        self._time += 0.016
        self.update()

    def paintEvent(self, _event):
        level = effects_level()
        if level == "off":
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        dark = isDarkTheme()
        palette = (
            [(37, 99, 235), (124, 58, 237), (6, 182, 212)]
            if dark
            else [(37, 99, 235), (14, 165, 233), (139, 92, 246)]
        )
        orb_alpha = (34 if level == "full" else 18) if dark else (20 if level == "full" else 10)
        painter.setPen(Qt.PenStyle.NoPen)

        for index, rgb in enumerate(palette):
            cx = rect.width() * (0.18 + 0.32 * index)
            cy = rect.height() * (0.62 if index == 1 else 0.28)
            cx += math.sin(self._time * (0.16 + index * 0.05) + index * 2.1) * rect.width() * 0.08
            cy += math.cos(self._time * (0.13 + index * 0.04) + index * 1.7) * rect.height() * 0.10
            radius = max(rect.width(), rect.height()) * (0.42 + index * 0.04)
            gradient = QRadialGradient(QPointF(cx, cy), radius)
            start = QColor(*rgb)
            start.setAlpha(orb_alpha)
            end = QColor(*rgb)
            end.setAlpha(0)
            gradient.setColorAt(0, start)
            gradient.setColorAt(1, end)
            painter.setBrush(gradient)
            painter.drawRect(rect)

        if level == "full":
            height = max(1, rect.height())
            width = max(1, rect.width())
            for particle in self._particles:
                x = particle["x"] * width + math.sin(
                    self._time * particle["speed"] + particle["phase"]
                ) * 14
                y = (particle["y"] * height - self._time * particle["drift"] * 10) % height
                color = QColor(*particle["color"])
                color.setAlpha(particle["alpha"])
                painter.setBrush(color)
                painter.drawEllipse(QPointF(x, y), particle["r"], particle["r"])


def install_ambient_background(page: QWidget, accent: str = "#2563EB") -> AmbientCanvas | None:
    """Attach an ambient layer to ``page`` without touching its layout."""
    canvas = AmbientCanvas(page, accent)
    canvas.setGeometry(page.rect())
    canvas.lower()
    return canvas


class TransitionOverlay(QWidget):
    """Fade-only page transition that never moves or resizes the page stack."""

    def __init__(self, stack: QWidget):
        super().__init__(stack)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAutoFillBackground(False)
        self._opacity = 0.0
        self._animation = QPropertyAnimation(self, b"opacity")
        self._animation.setDuration(290)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._animation.valueChanged.connect(self.update)
        stack.installEventFilter(self)
        self.setGeometry(stack.rect())
        self.raise_()

    def get_opacity(self) -> float:
        return self._opacity

    def set_opacity(self, value: float):
        self._opacity = max(0.0, min(1.0, float(value)))
        self.update()

    opacity = Property(float, get_opacity, set_opacity)

    def eventFilter(self, watched, event):
        if watched is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self.setGeometry(self.parentWidget().rect())
            self.raise_()
        return False

    def paintEvent(self, _event):
        if self._opacity <= 0 or effects_level() == "off":
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(self._opacity)
        color = QColor(96, 165, 250) if isDarkTheme() else QColor(14, 92, 173)
        color.setAlpha(42 if effects_level() == "full" else 26)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRect(self.rect())

    def play(self):
        if effects_level() == "off":
            return
        self.raise_()
        self._animation.stop()
        self._animation.setStartValue(0.0)
        self._animation.setKeyValueAt(0.38, 1.0)
        self._animation.setEndValue(0.0)
        self._animation.start()

    def stop(self):
        self._animation.stop()
        self.set_opacity(0.0)


def install_page_transitions(window: QWidget) -> TransitionOverlay | None:
    """Connect the FluentWindow page stack to the fade overlay."""
    stack = getattr(window, "stackedWidget", None)
    if stack is None:
        return None
    overlay = TransitionOverlay(stack)
    stack.currentChanged.connect(lambda *_: overlay.play())
    return overlay


class RevealCard(QWidget):
    """A scroll-revealed content card with a short opacity transition."""

    def __init__(self, title: str, body: str, accent: str = "#2563EB", parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)
        self._animation = QPropertyAnimation(self._effect, b"opacity")
        self._animation.setDuration(480)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._revealed = False

        self._card = CardWidget(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._card)
        inner = QVBoxLayout(self._card)
        inner.setContentsMargins(20, 16, 20, 16)
        inner.setSpacing(8)
        self._title = StrongBodyLabel(title, self._card)
        self._title.setStyleSheet(f"color: {accent};")
        self._body = BodyLabel(body, self._card)
        self._body.setWordWrap(True)
        inner.addWidget(self._title)
        inner.addWidget(self._body)
        self.setMinimumHeight(108)

    def reveal(self):
        if self._revealed:
            return
        self._revealed = True
        if effects_level() == "off":
            self._effect.setOpacity(1.0)
            return
        self._animation.setStartValue(self._effect.opacity())
        self._animation.setEndValue(1.0)
        self._animation.start()


class _SpectrumStage(QWidget):
    """Animated equalizer bars and a travelling progress highlight."""

    def __init__(self, accent: str, parent=None):
        super().__init__(parent)
        self._accent = QColor(accent)
        self._playing = False
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self.setMinimumHeight(116)
        self.setMaximumHeight(132)
        qconfig.themeChangedFinished.connect(self.update)

    def set_playing(self, playing: bool):
        self._playing = playing
        if playing:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _tick(self):
        if not self.isVisible() or effects_level() == "off":
            self._timer.stop()
            return
        self._phase += 0.09
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self._playing and effects_level() != "off":
            self._timer.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer.stop()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        base = QColor(30, 41, 59) if isDarkTheme() else QColor(241, 245, 249)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(base)
        painter.drawRoundedRect(rect, 12, 12)

        count = 28
        spacing = rect.width() / (count + 2)
        bar_width = max(2.0, spacing * 0.52)
        center_y = rect.center().y()
        for index in range(count):
            wave = math.sin(self._phase + index * 0.55)
            envelope = 0.35 + 0.65 * abs(math.sin(index / count * math.pi))
            height = (10 + 36 * envelope * (0.55 + 0.45 * wave)) if self._playing else 8
            x = rect.left() + spacing * (index + 1)
            color = QColor(self._accent)
            color.setAlpha(190 if self._playing else 96)
            painter.setBrush(color)
            bar = QRectF(x - bar_width / 2, center_y - height / 2, bar_width, height)
            painter.drawRoundedRect(bar, bar_width / 2, bar_width / 2)
            painter.drawEllipse(
                QPointF(x, center_y - height / 2), bar_width / 2, bar_width / 2
            )

        track = QRectF(rect.adjusted(16, -18, -16, -12))
        track.setHeight(4)
        painter.setBrush(QColor(148, 163, 184, 70))
        painter.drawRoundedRect(track, 2, 2)
        progress = 0.42 + math.sin(self._phase * 0.35) * 0.12 if self._playing else 0.42
        filled = QRectF(track)
        filled.setWidth(track.width() * progress)
        painter.setBrush(self._accent)
        painter.drawRoundedRect(filled, 2, 2)


class PlayerVisualizer(QWidget):
    """Self-contained player feedback demo with a play/pause control."""

    def __init__(self, accent: str = "#2563EB", parent=None):
        super().__init__(parent)
        self._stage = _SpectrumStage(accent, self)
        self._button = PrimaryPushButton(FluentIcon.PLAY, t("desktop.visual_player_play"), self)
        self._button.setFixedWidth(120)
        self._button.clicked.connect(self.toggle)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(self._stage, 1)
        layout.addWidget(self._button, 0, Qt.AlignmentFlag.AlignCenter)

    def toggle(self):
        playing = not self._stage._playing
        self._stage.set_playing(playing)
        self._button.setIcon(FluentIcon.PAUSE if playing else FluentIcon.PLAY)
        self._button.setText(
            t("desktop.visual_player_pause" if playing else "desktop.visual_player_play")
        )


class VisualEffectsDialog(QDialog):
    """Settings dialog for the three effect levels."""

    def __init__(self, parent=None):
        super().__init__(parent)
        apply_dialog_theme(self)
        self.setWindowTitle(t("desktop.visual_effects_settings"))
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        hint = CaptionLabel(t("desktop.visual_effects_hint"), self)
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self._group = QButtonGroup(self)
        self._buttons = {}
        labels = {
            "full": t("desktop.visual_effects_full"),
            "lite": t("desktop.visual_effects_lite"),
            "off": t("desktop.visual_effects_off"),
        }
        current = effects_level()
        for level in LEVELS:
            radio = RadioButton(labels[level], self)
            radio.setChecked(level == current)
            radio.toggled.connect(self._on_toggled)
            self._group.addButton(radio)
            self._buttons[level] = radio
            layout.addWidget(radio)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        localize_dialog_buttons(buttons)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_toggled(self, _checked=False):
        level = next((level for level, button in self._buttons.items() if button.isChecked()), None)
        if level is None:
            return
        settings = QSettings()
        settings.setValue(EFFECTS_SETTING, level)
        settings.sync()


class VisualShowcasePage(QWidget):
    """A browser-like scroll narrative demonstrating the four effect groups."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("visualShowcasePage")
        self._reveal_cards = []
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.viewport().setAutoFillBackground(False)
        root.addWidget(self.scroll)

        self.content = QWidget(self.scroll)
        self.content.setObjectName("visualShowcaseContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(22, 18, 22, 28)
        layout.setSpacing(16)
        self.scroll.setWidget(self.content)

        title = StrongBodyLabel(t("desktop.visual_showcase_title"), self.content)
        subtitle = CaptionLabel(t("desktop.visual_showcase_subtitle"), self.content)
        subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        motion_card = CardWidget(self.content)
        motion_layout = QVBoxLayout(motion_card)
        motion_layout.setContentsMargins(18, 14, 18, 16)
        motion_layout.setSpacing(8)
        motion_layout.addWidget(StrongBodyLabel(t("desktop.visual_motion_title"), motion_card))
        motion_body = BodyLabel(t("desktop.visual_motion_body"), motion_card)
        motion_body.setWordWrap(True)
        motion_layout.addWidget(motion_body)
        self._motion_demo = RevealCard(
            t("desktop.visual_motion_card_title"),
            t("desktop.visual_motion_card_body"),
            "#7C3AED",
            motion_card,
        )
        self._motion_demo.reveal()
        motion_layout.addWidget(self._motion_demo)
        transition_button = PrimaryPushButton(
            FluentIcon.CONSTRACT, t("desktop.visual_transition_demo"), motion_card
        )
        transition_button.clicked.connect(self._preview_transition)
        motion_layout.addWidget(transition_button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(motion_card)

        ambience_card = CardWidget(self.content)
        ambience_layout = QVBoxLayout(ambience_card)
        ambience_layout.setContentsMargins(18, 14, 18, 16)
        ambience_layout.setSpacing(8)
        ambience_layout.addWidget(StrongBodyLabel(t("desktop.visual_ambience_title"), ambience_card))
        ambience_body = BodyLabel(t("desktop.visual_ambience_body"), ambience_card)
        ambience_body.setWordWrap(True)
        ambience_layout.addWidget(ambience_body)
        layout.addWidget(ambience_card)

        story_header = StrongBodyLabel(t("desktop.visual_story_title"), self.content)
        layout.addWidget(story_header)
        story_body = BodyLabel(t("desktop.visual_story_body"), self.content)
        story_body.setWordWrap(True)
        layout.addWidget(story_body)
        for index in range(3):
            card = RevealCard(
                t(f"desktop.visual_story_card_{index + 1}_title"),
                t(f"desktop.visual_story_card_{index + 1}_body"),
                ("#2563EB", "#0EA5E9", "#7C3AED")[index],
                self.content,
            )
            self._reveal_cards.append(card)
            layout.addWidget(card)

        player_card = CardWidget(self.content)
        player_layout = QVBoxLayout(player_card)
        player_layout.setContentsMargins(18, 14, 18, 16)
        player_layout.setSpacing(10)
        player_layout.addWidget(StrongBodyLabel(t("desktop.visual_player_title"), player_card))
        player_body = BodyLabel(t("desktop.visual_player_body"), player_card)
        player_body.setWordWrap(True)
        player_layout.addWidget(player_body)
        player_layout.addWidget(PlayerVisualizer("#0EA5E9", player_card))
        layout.addWidget(player_card)
        layout.addStretch(1)

        self.scroll.verticalScrollBar().valueChanged.connect(self._check_reveals)

    def showEvent(self, event):
        super().showEvent(event)
        from PySide6.QtCore import QTimer

        QTimer.singleShot(120, self._check_reveals)

    def _check_reveals(self):
        viewport = self.scroll.viewport()
        bounds = viewport.rect()
        for card in self._reveal_cards:
            if card._revealed:
                continue
            if card.mapTo(viewport, QPoint(0, 0)).y() < bounds.height() - 40:
                card.reveal()

    def _preview_transition(self):
        window = self.window()
        overlay = getattr(window, "_visual_transition_overlay", None)
        if overlay is not None:
            overlay.play()
