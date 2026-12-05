"""Font-independent map controls, including the BRAIDS hand and pointer."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def tool_icon(kind):
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2, 2)
    p.setPen(QPen(QColor("white"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    path = QPainterPath()
    if kind == "pan":
        path.moveTo(7, 12)
        path.lineTo(7, 6); path.cubicTo(7, 3.5, 10, 3.5, 10, 6)
        path.lineTo(10, 10); path.lineTo(10, 3.5); path.cubicTo(10, 1, 13, 1, 13, 3.5)
        path.lineTo(13, 10); path.lineTo(13, 5); path.cubicTo(13, 2.5, 16, 2.5, 16, 5)
        path.lineTo(16, 11); path.lineTo(16, 8); path.cubicTo(16, 5.5, 19, 5.5, 19, 8)
        path.lineTo(19, 15); path.cubicTo(19, 18, 17, 20, 16, 22); path.lineTo(9, 22)
        path.cubicTo(7, 20, 5, 17, 3, 14); path.cubicTo(1, 11, 3.5, 9.5, 5, 11.5)
        path.lineTo(7, 14)
    elif kind == "select":
        path.moveTo(5, 2)
        for x, y in ((5, 20), (10, 15), (13, 22), (16, 20.5), (12.5, 14), (20, 14)):
            path.lineTo(x, y)
        path.closeSubpath()
        p.setBrush(QColor("white"))
        p.setPen(QPen(QColor("#26445b"), 1.))
    elif kind in ("zoom_in", "zoom_out"):
        p.drawLine(QPointF(5, 12), QPointF(19, 12))
        if kind == "zoom_in":
            p.drawLine(QPointF(12, 5), QPointF(12, 19))
    elif kind == "polygon":
        path.moveTo(4, 17)
        for x, y in ((5, 7), (14, 3), (21, 12), (16, 21)):
            path.lineTo(x, y)
        path.closeSubpath()
    elif kind == "line":
        path.moveTo(3, 20); path.lineTo(10, 7); path.lineTo(16, 15); path.lineTo(21, 3)
    elif kind == "edit":
        path.moveTo(4, 20)
        for x, y in ((6, 14), (17, 3), (21, 7), (10, 18), (4, 20)):
            path.lineTo(x, y)
        p.drawLine(QPointF(14, 6), QPointF(18, 10))
    elif kind == "finish":
        path.moveTo(4, 12); path.lineTo(9, 18); path.lineTo(21, 5)
    elif kind == "cancel":
        p.drawLine(QPointF(5, 5), QPointF(19, 19))
        p.drawLine(QPointF(5, 19), QPointF(19, 5))
    elif kind == "style":
        p.drawEllipse(QRectF(3, 3, 18, 18))
        p.setBrush(QColor("white"))
        p.drawPie(QRectF(3, 3, 18, 18), 90 * 16, 180 * 16)
    else:
        p.end()
        raise ValueError(f"Unknown map icon: {kind}")
    p.drawPath(path)
    p.end()
    return QIcon(pixmap)
