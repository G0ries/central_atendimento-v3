"""Ícones desenhados em código (nítidos em qualquer tema e escala)."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _dashboard(p, c):
    for x, y in ((3, 3), (11, 3), (3, 11), (11, 11)):
        p.drawRoundedRect(QRectF(x, y, 6, 6), 1.6, 1.6)


def _team(p, c):
    p.drawEllipse(QPointF(7.5, 7), 2.8, 2.8)
    p.drawArc(QRectF(2, 12, 11, 9), 0, 180 * 16)
    p.drawEllipse(QPointF(14, 7.8), 2.2, 2.2)
    p.drawArc(QRectF(11.5, 12.5, 7, 7), 0, 180 * 16)


def _person(p, c):
    p.drawEllipse(QPointF(10, 7), 3.2, 3.2)
    p.drawArc(QRectF(4, 12, 12, 10), 0, 180 * 16)


def _building(p, c):
    p.drawRoundedRect(QRectF(4.5, 3, 11, 14), 1.6, 1.6)
    for x, y in ((7, 6), (11, 6), (7, 9.5), (11, 9.5)):
        p.fillRect(QRectF(x, y, 2, 2), c)
    p.drawLine(QPointF(8.5, 17), QPointF(8.5, 14))
    p.drawLine(QPointF(11.5, 17), QPointF(11.5, 14))


def _history(p, c):
    p.drawEllipse(QPointF(10, 10), 7, 7)
    p.drawPolyline([QPointF(10, 5.8), QPointF(10, 10), QPointF(13, 11.6)])


def _settings(p, c):
    for y, knob in ((5, 13), (10, 7), (15, 12)):
        p.drawLine(QPointF(3, y), QPointF(17, y))
        p.setBrush(c)
        p.drawEllipse(QPointF(knob, y), 2.2, 2.2)
        p.setBrush(Qt.NoBrush)


def _play(p, c):
    path = QPainterPath()
    path.moveTo(6, 3.5)
    path.lineTo(16, 10)
    path.lineTo(6, 16.5)
    path.closeSubpath()
    p.setBrush(c)
    p.drawPath(path)


def _theme(p, c):
    p.drawEllipse(QPointF(10, 10), 6.5, 6.5)
    half = QPainterPath()
    half.moveTo(10, 3.5)
    half.arcTo(QRectF(3.5, 3.5, 13, 13), 90, 180)
    half.closeSubpath()
    p.fillPath(half, c)


DRAWERS = {"dashboard": _dashboard, "team": _team, "person": _person, "building": _building,
           "history": _history, "settings": _settings, "play": _play, "theme": _theme}


def _pixmap(name: str, color: str, size: int = 20) -> QPixmap:
    ratio = 2
    pixmap = QPixmap(size * ratio, size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), 1.7)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    DRAWERS[name](painter, QColor(color))
    painter.end()
    return pixmap


def make_icon(name: str, color: str, checked_color: str = "#FFFFFF") -> QIcon:
    icon = QIcon()
    icon.addPixmap(_pixmap(name, color), QIcon.Normal, QIcon.Off)
    icon.addPixmap(_pixmap(name, checked_color), QIcon.Normal, QIcon.On)
    return icon
