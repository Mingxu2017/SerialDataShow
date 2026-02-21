import sys
import queue
from collections import deque

import pyqtgraph as pg
import serial
import serial.tools.list_ports
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class SerialPlotter(QMainWindow):
    BAUD_RATES = [
        9600,
        19200,
        38400,
        57600,
        115200,
        230400,
        460800,
        921600,
    ]

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("串口实时绘图 - PyQt6 + PyQtGraph")
        self.resize(1080, 680)

        self.serial_port: serial.Serial | None = None
        self.read_timer = QTimer(self)
        self.read_timer.timeout.connect(self.read_serial_data)

        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self.update_plot)

        self.data_queue: queue.Queue[float] = queue.Queue()
        self.plot_buffer = deque(maxlen=1500)

        self.init_ui()
        self.refresh_ports()

    def init_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(18, 18, 18, 18)
        root_layout.setSpacing(14)

        control_card = QFrame()
        control_card.setObjectName("controlCard")
        control_layout = QGridLayout(control_card)
        control_layout.setContentsMargins(16, 16, 16, 16)
        control_layout.setHorizontalSpacing(14)
        control_layout.setVerticalSpacing(12)

        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(220)

        self.baud_combo = QComboBox()
        for baud in self.BAUD_RATES:
            self.baud_combo.addItem(str(baud), baud)
        self.baud_combo.setCurrentText("115200")

        self.refresh_btn = QPushButton("刷新串口")
        self.refresh_btn.clicked.connect(self.refresh_ports)

        self.connect_btn = QPushButton("连接")
        self.connect_btn.clicked.connect(self.toggle_connection)

        self.clear_btn = QPushButton("清空曲线")
        self.clear_btn.clicked.connect(self.clear_plot)

        self.window_spin = QSpinBox()
        self.window_spin.setRange(100, 10000)
        self.window_spin.setValue(1500)
        self.window_spin.setSingleStep(100)
        self.window_spin.valueChanged.connect(self.set_window_size)

        control_layout.addWidget(QLabel("串口："), 0, 0)
        control_layout.addWidget(self.port_combo, 0, 1)
        control_layout.addWidget(self.refresh_btn, 0, 2)

        control_layout.addWidget(QLabel("波特率："), 1, 0)
        control_layout.addWidget(self.baud_combo, 1, 1)
        control_layout.addWidget(self.connect_btn, 1, 2)

        control_layout.addWidget(QLabel("滚动窗口点数："), 2, 0)
        control_layout.addWidget(self.window_spin, 2, 1)
        control_layout.addWidget(self.clear_btn, 2, 2)

        root_layout.addWidget(control_card)

        self.status_label = QLabel("状态：未连接")
        self.status_label.setObjectName("statusLabel")
        root_layout.addWidget(self.status_label)

        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground("#11161d")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.22)
        self.plot_widget.setLabel("left", "Value")
        self.plot_widget.setLabel("bottom", "Samples")
        self.plot_widget.addLegend()
        self.plot_curve = self.plot_widget.plot(
            pen=pg.mkPen(color="#57c7ff", width=2),
            name="Serial Float Data",
        )
        root_layout.addWidget(self.plot_widget, stretch=1)

    def refresh_ports(self) -> None:
        current_text = self.port_combo.currentText()
        self.port_combo.clear()
        ports = sorted(serial.tools.list_ports.comports(), key=lambda p: p.device)
        for port in ports:
            self.port_combo.addItem(f"{port.device} ({port.description})", port.device)

        if self.port_combo.count() == 0:
            self.port_combo.addItem("未检测到串口", None)
            self.port_combo.setEnabled(False)
            self.connect_btn.setEnabled(False)
            self.status_label.setText("状态：未检测到可用串口")
        else:
            self.port_combo.setEnabled(True)
            self.connect_btn.setEnabled(True)
            idx = self.port_combo.findText(current_text)
            self.port_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self.status_label.setText("状态：请选择串口并连接")

    def toggle_connection(self) -> None:
        if self.serial_port and self.serial_port.is_open:
            self.disconnect_serial()
        else:
            self.connect_serial()

    def connect_serial(self) -> None:
        port = self.port_combo.currentData()
        baud = self.baud_combo.currentData()
        if not port:
            QMessageBox.warning(self, "提示", "请先选择可用串口")
            return

        try:
            self.serial_port = serial.Serial(port=port, baudrate=baud, timeout=0)
        except serial.SerialException as exc:
            QMessageBox.critical(self, "连接失败", f"无法打开串口 {port}\n{exc}")
            self.serial_port = None
            return

        self.read_timer.start(12)
        self.update_timer.start(25)
        self.connect_btn.setText("断开")
        self.status_label.setText(f"状态：已连接 {port} @ {baud}")

    def disconnect_serial(self) -> None:
        self.read_timer.stop()
        self.update_timer.stop()
        if self.serial_port:
            self.serial_port.close()
            self.serial_port = None
        self.connect_btn.setText("连接")
        self.status_label.setText("状态：已断开")

    def clear_plot(self) -> None:
        self.plot_buffer.clear()
        while not self.data_queue.empty():
            self.data_queue.get_nowait()
        self.plot_curve.setData([])

    def set_window_size(self, size: int) -> None:
        values = list(self.plot_buffer)
        self.plot_buffer = deque(values[-size:], maxlen=size)

    def read_serial_data(self) -> None:
        if not self.serial_port or not self.serial_port.is_open:
            return

        try:
            pending = self.serial_port.in_waiting
            if pending <= 0:
                return
            raw = self.serial_port.read(pending)
        except serial.SerialException:
            self.status_label.setText("状态：串口读取失败，已断开")
            self.disconnect_serial()
            return

        for line in raw.splitlines():
            try:
                value = float(line.decode(errors="ignore").strip())
                self.data_queue.put_nowait(value)
            except ValueError:
                continue

    def update_plot(self) -> None:
        updated = False
        for _ in range(250):
            if self.data_queue.empty():
                break
            self.plot_buffer.append(self.data_queue.get_nowait())
            updated = True

        if updated:
            self.plot_curve.setData(list(self.plot_buffer))

    def closeEvent(self, event) -> None:  # noqa: N802
        self.disconnect_serial()
        super().closeEvent(event)


def set_dark_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()

    palette.setColor(QPalette.ColorRole.Window, QColor(18, 21, 27))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(230, 234, 239))
    palette.setColor(QPalette.ColorRole.Base, QColor(24, 29, 36))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(30, 36, 44))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(230, 234, 239))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(230, 234, 239))
    palette.setColor(QPalette.ColorRole.Text, QColor(230, 234, 239))
    palette.setColor(QPalette.ColorRole.Button, QColor(37, 43, 53))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(230, 234, 239))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(255, 79, 79))
    palette.setColor(QPalette.ColorRole.Link, QColor(88, 171, 255))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(65, 124, 196))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))

    app.setPalette(palette)
    app.setStyleSheet(
        """
        QWidget {
            font-family: 'Microsoft YaHei', 'Segoe UI', sans-serif;
            font-size: 14px;
        }

        QFrame#controlCard {
            border: 1px solid #293241;
            border-radius: 12px;
            background-color: #171d26;
        }

        QLabel#statusLabel {
            padding: 6px 4px;
            color: #99d98c;
            font-weight: 600;
        }

        QPushButton {
            border: 1px solid #3b4a5f;
            border-radius: 8px;
            background: #2b3442;
            padding: 6px 12px;
        }

        QPushButton:hover {
            background: #334055;
        }

        QPushButton:pressed {
            background: #202833;
        }

        QComboBox, QSpinBox {
            border: 1px solid #3b4a5f;
            border-radius: 8px;
            padding: 4px 8px;
            background-color: #202833;
        }
        """
    )


def main() -> None:
    app = QApplication(sys.argv)
    set_dark_theme(app)
    window = SerialPlotter()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
