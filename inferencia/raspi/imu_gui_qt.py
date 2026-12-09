"""Cliente PyQt6 B1/B2: red en QThread, inferencia en proceso del receptor."""
import argparse
import json
import logging
import math
import queue
import sys
import urllib.error
import urllib.request
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, QThread, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

MODELS = [
    ('Naive_Bayes', 'Naive Bayes'),
    ('Random_Forest', 'Random Forest'),
    ('SVM_RBF', 'SVM'),
    ('CNN', 'CNN sobre GAF'),
    ('LSTM', 'LSTM'),
    ('Stacking', 'CNN+LSTM'),
]

ASSETS_DIR = Path(__file__).with_name('assets')

logging.basicConfig(
    filename=str(Path(__file__).resolve().with_name('imu_gui_qt.log')),
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
)

ACTIVITY_ACCENTS = {
    'Caminar': '#38e8ff',
    'Trotar': '#52f2a8',
    'Correr': '#ffbe55',
    'Saltar': '#c78bff',
    'Quieto': '#8ea8cc',
}

QSS = """
QMainWindow, QWidget#root {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #070d18,
        stop: 0.55 #0b1424,
        stop: 1 #081822
    );
    color: #e6f1ff;
    font-family: "Inter", "Noto Sans", "Segoe UI", sans-serif;
    font-size: 13px;
}

QFrame#card, QFrame#heroCard, QFrame#plotCard {
    background: rgba(15, 25, 42, 225);
    border: 1px solid rgba(86, 178, 255, 58);
    border-radius: 16px;
}

QFrame#heroCard {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 rgba(16, 33, 56, 240),
        stop: 1 rgba(12, 22, 38, 235)
    );
    border: 1px solid rgba(56, 232, 255, 110);
}

QLabel#eyebrow {
    color: #5ce1ff;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.6px;
}

QLabel#title {
    color: #f4f9ff;
    font-size: 23px;
    font-weight: 700;
}

QLabel#muted {
    color: #8ca4c4;
    font-size: 12px;
}

QLabel#prediction {
    color: #38e8ff;
    font-size: 36px;
    font-weight: 800;
    letter-spacing: 0.4px;
}

QLabel#metricValue {
    color: #eef6ff;
    font-size: 17px;
    font-weight: 700;
}

QLabel#pill {
    background: rgba(56, 232, 255, 26);
    border: 1px solid rgba(56, 232, 255, 95);
    border-radius: 999px;
    color: #8cf2ff;
    font-size: 11px;
    font-weight: 700;
    padding: 5px 12px;
}

QComboBox {
    background: #0a1322;
    border: 1px solid #2b4568;
    border-radius: 10px;
    color: #e8f3ff;
    padding: 8px 12px;
    min-height: 20px;
}

QComboBox:hover {
    border-color: #38e8ff;
}

QComboBox::drop-down {
    border: none;
    width: 26px;
}

QComboBox QAbstractItemView {
    background: #0d182b;
    border: 1px solid #38e8ff;
    color: #e8f3ff;
    selection-background-color: #193b5c;
}

QPushButton {
    background: #14263f;
    border: 1px solid #335882;
    border-radius: 10px;
    color: #e6f2ff;
    font-weight: 700;
    padding: 9px 16px;
}

QPushButton:hover {
    border-color: #4be9ff;
    background: #1a3354;
}

QPushButton#primary {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #26d6ff,
        stop: 1 #43f0a6
    );
    border: none;
    color: #06181c;
}

QPushButton#primary:hover {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #5ce6ff,
        stop: 1 #6bf7ba
    );
}

QPushButton#danger {
    background: rgba(255, 134, 92, 34);
    border: 1px solid rgba(255, 154, 118, 140);
    color: #ffc5ad;
}

QPushButton#danger:hover {
    background: rgba(255, 134, 92, 58);
}

QPushButton:disabled {
    background: #111b2b;
    border-color: #213047;
    color: #566b88;
}

QProgressBar {
    background: #091220;
    border: 1px solid #243b59;
    border-radius: 6px;
    height: 10px;
    text-align: center;
}

QProgressBar::chunk {
    border-radius: 5px;
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #38e8ff,
        stop: 1 #52f2a8
    );
}
"""


class Network(QThread):
    update = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url.rstrip('/')
        self.commands = queue.Queue(maxsize=8)

    def enqueue(self, path, body=None):
        try:
            self.commands.put_nowait((path, body))
        except queue.Full:
            self.error.emit('Esperar a que termine la solicitud anterior')

    def request(self, path, body=None, post=False):
        request = urllib.request.Request(
            self.url + path,
            data=(json.dumps(body).encode() if body is not None else b'') if post else None,
            headers={'X-TIC3-Control': '1', 'Content-Type': 'application/json'},
            method='POST' if post else 'GET',
        )
        try:
            with urllib.request.urlopen(request, timeout=0.8) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            raise ValueError(json.load(error).get('error', str(error))) from error

    def run(self):
        while not self.isInterruptionRequested():
            try:
                try:
                    path, body = self.commands.get_nowait()
                    self.request(path, body, post=True)
                except queue.Empty:
                    pass
                snapshot = self.request('/api/inference')
                snapshot['capture'] = self.request('/api/status')
                self.update.emit(snapshot)
            except Exception as error:
                self.error.emit(str(error))
            self.msleep(200)


class MascotBadge(QWidget):
    """Muestra PNG/WebP de assets/ o dibuja Tux / emblema Pokémon vectorial."""

    def __init__(self, kind='tux', size=64):
        super().__init__()
        self.kind = kind
        self.phase = 0.0
        self.pixmap = self._load_pixmap(kind)
        self.setFixedSize(size, size)

    def set_kind(self, kind):
        if kind != self.kind:
            self.kind = kind
            self.pixmap = self._load_pixmap(kind)
            self.update()

    def set_phase(self, phase):
        self.phase = phase
        self.update()

    @staticmethod
    def _load_pixmap(kind):
        for ext in ('png', 'webp', 'jpg'):
            candidate = ASSETS_DIR / f'{kind}.{ext}'
            if candidate.is_file():
                pix = QPixmap(str(candidate))
                if not pix.isNull():
                    return pix
        return None

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2

        glow = QRadialGradient(cx, cy, w * 0.5)
        accent = QColor('#38e8ff' if self.kind == 'tux' else '#c78bff')
        glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 80))
        glow.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
        p.fillRect(self.rect(), glow)

        # Aro orbital sutil
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 115), 1.4))
        p.drawEllipse(QRectF(4, 4, w - 8, h - 8))
        orbit_x = cx + math.cos(self.phase) * (w / 2 - 4)
        orbit_y = cy + math.sin(self.phase) * (h / 2 - 4)
        p.setBrush(accent)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(orbit_x, orbit_y), 3.0, 3.0)

        if self.pixmap is not None:
            scaled = self.pixmap.scaled(
                w - 14,
                h - 14,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            p.drawPixmap(int((w - scaled.width()) / 2), int((h - scaled.height()) / 2), scaled)
            return

        if self.kind == 'tux':
            self._draw_tux(p, w, h)
        else:
            self._draw_poke_emblem(p, w, h)

    @staticmethod
    def _draw_tux(p, w, h):
        s = min(w, h) / 64.0
        p.save()
        p.scale(s, s)
        # Cuerpo
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#111827'))
        p.drawEllipse(QRectF(16, 13, 32, 40))
        # Panza
        p.setBrush(QColor('#f2f7ff'))
        p.drawEllipse(QRectF(21, 25, 22, 25))
        # Ojos
        p.setBrush(QColor('#ffffff'))
        p.drawEllipse(QRectF(23, 18, 7, 8))
        p.drawEllipse(QRectF(34, 18, 7, 8))
        p.setBrush(QColor('#0b1322'))
        p.drawEllipse(QRectF(26, 20, 3.2, 4.0))
        p.drawEllipse(QRectF(35, 20, 3.2, 4.0))
        # Pico
        beak = QPainterPath()
        beak.moveTo(27, 26)
        beak.lineTo(37, 26)
        beak.lineTo(32, 31)
        beak.closeSubpath()
        p.setBrush(QColor('#ffb84d'))
        p.drawPath(beak)
        # Patas
        p.drawEllipse(QRectF(18, 49, 12, 6))
        p.drawEllipse(QRectF(34, 49, 12, 6))
        p.restore()

    @staticmethod
    def _draw_poke_emblem(p, w, h):
        s = min(w, h) / 64.0
        p.save()
        p.scale(s, s)
        rect = QRectF(13, 13, 38, 38)
        # Mitad superior (aura cian-violeta)
        top_grad = QLinearGradient(13, 13, 51, 32)
        top_grad.setColorAt(0.0, QColor('#4f7cff'))
        top_grad.setColorAt(1.0, QColor('#38e8ff'))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(top_grad)
        p.drawChord(rect, 0, 180 * 16)
        # Mitad inferior
        p.setBrush(QColor('#e8f2ff'))
        p.drawChord(rect, 180 * 16, 180 * 16)
        # Banda central y núcleo
        p.setPen(QPen(QColor('#0b1424'), 3.2))
        p.drawLine(QPointF(13, 32), QPointF(51, 32))
        p.setBrush(QColor('#e8f2ff'))
        p.drawEllipse(QRectF(26, 26, 12, 12))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#38e8ff'))
        p.drawEllipse(QRectF(29.5, 29.5, 5, 5))
        p.restore()


class SignalPlot(QWidget):
    def __init__(self):
        super().__init__()
        self.samples = []
        self.local_esp = False
        self.setMinimumHeight(290)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bg = QLinearGradient(0, 0, 0, self.height())
        bg.setColorAt(0.0, QColor('#0a1322'))
        bg.setColorAt(1.0, QColor('#08101c'))
        painter.setBrush(bg)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)

        painter.setFont(QFont('Inter', 10, QFont.Weight.DemiBold))
        painter.setPen(QColor('#cbe0fa'))
        source = 'ESP32 · inferencia local + señal' if self.local_esp else 'Raspberry Pi · inferencia host'
        painter.drawText(16, 24, f'Aceleración XYZ (g) · 400 muestras · 200 Hz · {source}')

        if not self.samples:
            painter.setPen(QColor('#7f98ba'))
            painter.drawText(16, 62, 'Esperando muestras TCP…')
            return

        values = [v for row in self.samples for v in row]
        limit = max(1.0, max(abs(v) for v in values) * 1.1)
        left, top, width, height = 56, 42, self.width() - 76, self.height() - 80

        # Grilla horizontal
        for ratio in (0.0, 0.25, 0.5, 0.75, 1.0):
            y = top + height * ratio
            is_zero = ratio == 0.5
            painter.setPen(
                QPen(QColor(86, 178, 255, 85 if is_zero else 32), 1.0, Qt.PenStyle.SolidLine if is_zero else Qt.PenStyle.DashLine)
            )
            painter.drawLine(QPointF(left, y), QPointF(left + width, y))
            if ratio in (0.0, 0.5, 1.0):
                painter.setPen(QColor('#88a2c4'))
                painter.drawText(8, int(y) + 4, f'{limit * (1 - 2 * ratio):+.1f}')

        # Grilla vertical
        for col in (0.25, 0.5, 0.75):
            x = left + width * col
            painter.setPen(QPen(QColor(86, 178, 255, 24), 1.0, Qt.PenStyle.DotLine))
            painter.drawLine(QPointF(x, top), QPointF(x, top + height))

        denom = max(1, len(self.samples) - 1, 399)
        axes = (('ax', '#38e8ff'), ('ay', '#52f2a8'), ('az', '#ffbe55'))
        for axis, hex_color in enumerate(axes):
            name, color_str = hex_color
            base = QColor(color_str)
            points = QPolygonF(
                [
                    QPointF(left + i * width / denom, top + height * (0.5 - row[axis] / (2 * limit)))
                    for i, row in enumerate(self.samples)
                ]
            )
            # Halo sutil
            painter.setPen(QPen(QColor(base.red(), base.green(), base.blue(), 48), 5.0))
            painter.drawPolyline(points)
            # Trazo principal
            painter.setPen(QPen(base, 1.8))
            painter.drawPolyline(points)

            # Leyenda inferior con valor instantáneo
            lx = left + axis * 125
            ly = self.height() - 12
            painter.setBrush(base)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(lx + 4, ly - 4), 4.0, 4.0)
            painter.setPen(QColor('#d9e9ff'))
            latest = self.samples[-1][axis]
            painter.drawText(lx + 14, ly, f'{name}: {latest:+.2f} g')


class Window(QMainWindow):
    def __init__(self, url):
        super().__init__()
        self.setWindowTitle('TIC3 · Partes B1/B2 · Inferencia HAR')
        self.resize(1080, 740)
        self.setStyleSheet(QSS)

        root = QWidget()
        root.setObjectName('root')
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(14)

        # Header
        header = QHBoxLayout()
        header.setSpacing(14)
        self.linux_badge = MascotBadge('tux', size=60)
        header.addWidget(self.linux_badge)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        eyebrow = QLabel('TIC3 · BMI270 200 HZ · TELEMETRÍA HAR')
        eyebrow.setObjectName('eyebrow')
        title = QLabel('Reconocimiento de actividad · Raspberry / ESP32')
        title.setObjectName('title')
        title_col.addWidget(eyebrow)
        title_col.addWidget(title)
        header.addLayout(title_col, 1)

        self.transport_pill = QLabel('CONECTANDO')
        self.transport_pill.setObjectName('pill')
        header.addWidget(self.transport_pill)

        self.poke_badge = MascotBadge('pokemon', size=60)
        header.addWidget(self.poke_badge)
        layout.addLayout(header)

        # Barra de control
        control_card = QFrame()
        control_card.setObjectName('card')
        row = QHBoxLayout(control_card)
        row.setContentsMargins(16, 12, 16, 12)
        row.setSpacing(10)

        dest_lbl = QLabel('Destino')
        dest_lbl.setObjectName('muted')
        row.addWidget(dest_lbl)
        self.destination = QComboBox()
        self.destination.addItems(['Raspberry Pi', 'ESP32'])
        row.addWidget(self.destination)

        model_lbl = QLabel('Modelo')
        model_lbl.setObjectName('muted')
        row.addWidget(model_lbl)
        self.selector = QComboBox()
        for key, label in MODELS:
            self.selector.addItem(label, key)
        row.addWidget(self.selector, 1)

        load = QPushButton('Cargar modelo')
        self.start = QPushButton('Iniciar inferencia')
        self.start.setObjectName('primary')
        stop = QPushButton('Detener')
        stop.setObjectName('danger')
        row.addWidget(load)
        row.addWidget(self.start)
        row.addWidget(stop)
        layout.addWidget(control_card)

        # Hero de inferencia + métricas
        hero = QFrame()
        hero.setObjectName('heroCard')
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(20, 16, 20, 16)
        hero_layout.setSpacing(18)

        self.target_mascot = MascotBadge('tux', size=86)
        hero_layout.addWidget(self.target_mascot)

        pred_col = QVBoxLayout()
        pred_col.setSpacing(4)
        self.active = QLabel('Modelo activo: ninguno')
        self.active.setObjectName('muted')
        self.prediction = QLabel('Esperando modelo y señal')
        self.prediction.setObjectName('prediction')
        self.confidence_bar = QProgressBar()
        self.confidence_bar.setRange(0, 100)
        self.confidence_bar.setValue(0)
        self.confidence_bar.setTextVisible(False)
        self.progress = QLabel('')
        self.progress.setObjectName('muted')
        pred_col.addWidget(self.active)
        pred_col.addWidget(self.prediction)
        pred_col.addWidget(self.confidence_bar)
        pred_col.addWidget(self.progress)
        hero_layout.addLayout(pred_col, 2)

        stats = QGridLayout()
        stats.setHorizontalSpacing(18)
        stats.setVerticalSpacing(6)
        conf_title = QLabel('CONFIANZA')
        conf_title.setObjectName('eyebrow')
        lat_title = QLabel('INFERENCIA')
        lat_title.setObjectName('eyebrow')
        ram_title = QLabel('MEMORIA')
        ram_title.setObjectName('eyebrow')

        self.confidence_value = QLabel('—')
        self.confidence_value.setObjectName('metricValue')
        self.latency_value = QLabel('— ms')
        self.latency_value.setObjectName('metricValue')
        self.memory = QLabel('RAM: —')
        self.memory.setObjectName('muted')
        self.memory.setWordWrap(True)

        stats.addWidget(conf_title, 0, 0)
        stats.addWidget(lat_title, 0, 1)
        stats.addWidget(self.confidence_value, 1, 0)
        stats.addWidget(self.latency_value, 1, 1)
        stats.addWidget(ram_title, 2, 0, 1, 2)
        stats.addWidget(self.memory, 3, 0, 1, 2)
        hero_layout.addLayout(stats, 1)
        layout.addWidget(hero)

        # Gráfica
        plot_card = QFrame()
        plot_card.setObjectName('plotCard')
        plot_layout = QVBoxLayout(plot_card)
        plot_layout.setContentsMargins(10, 10, 10, 10)
        self.plot = SignalPlot()
        plot_layout.addWidget(self.plot)
        layout.addWidget(plot_card, 1)

        # Estado inferior
        self.status = QLabel('Conectando a ' + url)
        self.status.setObjectName('muted')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        # Animación orbital discreta
        self._phase = 0.0
        self._anim = QTimer(self)
        self._anim.timeout.connect(self._tick_badges)
        self._anim.start(60)

        # Red (mismos endpoints y payloads originales)
        self.network = Network(url)
        self.network.update.connect(self.refresh)
        self.network.error.connect(self.show_error)
        load.clicked.connect(
            lambda: self.network.enqueue('/api/inference/model', {'model': self.selector.currentData()})
        )
        self.start.clicked.connect(lambda: self.network.enqueue('/api/inference/start'))
        stop.clicked.connect(lambda: self.network.enqueue('/api/stop'))
        self.destination.activated.connect(
            lambda i: self.network.enqueue('/api/inference/destination', {'destination': 'esp32' if i else 'raspberry'})
        )
        self.network.start()

    def _tick_badges(self):
        self._phase += 0.08
        self.linux_badge.set_phase(self._phase)
        self.poke_badge.set_phase(-self._phase * 0.9)
        self.target_mascot.set_phase(self._phase * 1.1)

    def _set_prediction_accent(self, color_hex):
        self.prediction.setStyleSheet(
            f'color: {color_hex}; font-size: 36px; font-weight: 800; letter-spacing: 0.4px;'
        )

    def show_error(self, message):
        self.status.setText('Error: ' + message)
        self.transport_pill.setText('SIN ENLACE')
        self.prediction.setText('Sin resultado vigente')
        self._set_prediction_accent('#ff9a76')
        self.confidence_value.setText('—')
        self.latency_value.setText('— ms')
        self.confidence_bar.setValue(0)

    def refresh(self, state):
        # PyQt exits the application when an exception escapes a signal slot.
        # Keep malformed or incomplete telemetry from taking down the GUI.
        try:
            self._refresh(state)
        except Exception:
            logging.exception('Error actualizando la GUI desde el estado de inferencia')
            self.status.setText('Error al actualizar la interfaz; revisa imu_gui_qt.log')
            self.transport_pill.setText('ERROR DE DATOS')
            self.prediction.setText('Esperando estado válido de inferencia')
            self._set_prediction_accent('#ff9a76')
            self.confidence_value.setText('—')
            self.latency_value.setText('— ms')
            self.confidence_bar.setValue(0)

    def _refresh(self, state):
        esp = state.get('esp32', {})
        is_esp = state.get('destination') == 'esp32'
        self.destination.setCurrentIndex(1 if is_esp else 0)
        self.target_mascot.set_kind('pokemon' if is_esp else 'tux')

        self.progress.setText(
            f"Carga ESP32: {esp.get('progress', 0):.0%}"
            if esp.get('loading')
            else ('Cambio de destino pendiente' if esp.get('requested_destination') != esp.get('destination') else '')
        )

        active = state['active_model']
        label = dict(MODELS).get(active, 'ninguno')
        text = f"Modelo activo: {label} · Destino: {'ESP32' if is_esp else 'Raspberry Pi'}"
        if state['loading']:
            text += ' · Cargando ' + dict(MODELS)[state['requested_model']]
        self.active.setText(text)

        result = state.get('result')
        if result and not state['stale'] and result['model'] == active:
            activity = result['activity']
            self.prediction.setText(activity)
            self._set_prediction_accent(ACTIVITY_ACCENTS.get(activity, '#38e8ff'))
            confidence = result['confidence']
            if confidence is not None:
                self.confidence_value.setText(f'{confidence:.1%}')
                self.confidence_bar.setValue(max(0, min(100, int(round(confidence * 100)))))
            else:
                score = result.get('decision_score')
                if score is None:
                    # Quiet-gate results and uncalibrated classifiers can have
                    # neither probability nor decision margin.
                    self.confidence_value.setText('—')
                    self.confidence_bar.setValue(0)
                else:
                    self.confidence_value.setText(f'margen {score:.3f}')
                    self.confidence_bar.setValue(50)
            self.latency_value.setText(f"{result['inference_ms']:.2f} ms")
            if is_esp:
                m = result['memory']
                self.memory.setText(
                    f"RAM libre: {m['free'] / 1024:.1f} KiB · mín {m['minimum'] / 1024:.1f} KiB · "
                    f"bloque {m['largest'] / 1024:.1f} KiB · Flash {m['model_bytes'] / 1024:.1f} KiB"
                )
            else:
                self.memory.setText(
                    f"RAM proceso: {result['rss_mb']:.1f} MiB · pico {result['peak_rss_mb']:.1f} MiB · "
                    f"protocolo {result['protocol']}"
                )
        else:
            self.prediction.setText('Esperando 400 muestras' if active else 'Selecciona y carga un modelo')
            self._set_prediction_accent('#9ec0e6')
            self.confidence_value.setText('—')
            self.latency_value.setText('— ms')
            self.confidence_bar.setValue(0)
            memory = state.get('memory')
            self.memory.setText(
                (
                    f"RAM interna libre: {memory['free'] / 1024:.1f} KiB"
                    if is_esp
                    else f"RAM proceso cargado: {memory['loaded_mb']:.1f} MiB"
                )
                if active and memory
                else 'RAM: —'
            )

        self.plot.local_esp = is_esp
        self.plot.samples = state['signal']
        self.plot.update()

        peers = state['capture']['peers']
        online = [p for p in peers if p['online']]
        self.start.setEnabled(
            bool(active) and not esp.get('pending_commands') and len(online) == 1 and not online[0]['desired']
        )
        peer_status = online[0]['state'] if len(online) == 1 else 'Sin ESP conectada' if not online else 'Seleccionar una única ESP'
        self.transport_pill.setText((state['transport'] or 'B1 EN ESPERA').upper())
        self.status.setText(
            esp.get('error')
            or state.get('error')
            or f"{peer_status} · {state['transport'] or 'Esperando transporte B1'} · ventanas omitidas: {state['dropped_windows']}"
        )

    def closeEvent(self, event):
        self._anim.stop()
        self.network.requestInterruption()
        self.network.wait(3000)
        event.accept()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:8080')
    parser.add_argument('--smoke-png', help='Prueba offscreen: guardar captura y salir')
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    window = Window(args.url)
    window.show()
    if args.smoke_png:
        def finish():
            window.grab().save(args.smoke_png)
            window.close()
            app.quit()

        QTimer.singleShot(3000, finish)
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
