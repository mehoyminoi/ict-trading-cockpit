"""Read-only chart viewing with fit-to-window and explicit pixel-scale controls."""
from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QVBoxLayout,
)


class ChartImageDialog(QDialog):
    def __init__(self, pixmap, title, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setWindowTitle(title)
        self.scale = 1.0
        self.fit_button = QPushButton("Fit")
        self.fit_button.setCheckable(True)
        self.fit_button.setChecked(True)
        self.fit_button.setShortcut("F")
        self.fit_button.setToolTip("Fit the whole chart to the window (F)")
        self.actual_button = QPushButton("100%")
        self.actual_button.setShortcut("Ctrl+0")
        self.zoom_out_button = QPushButton("Zoom out")
        self.zoom_out_button.setShortcut("Ctrl+-")
        self.zoom_in_button = QPushButton("Zoom in")
        self.zoom_in_button.setShortcut("Ctrl++")
        self.scale_label = QLabel()
        controls = QHBoxLayout()
        for button in (self.fit_button, self.actual_button, self.zoom_out_button, self.zoom_in_button):
            controls.addWidget(button)
        controls.addWidget(self.scale_label)
        controls.addStretch()
        self.chart = QLabel()
        self.chart.setPixmap(pixmap)
        self.chart.setScaledContents(True)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.chart)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.viewport().installEventFilter(self)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(controls)
        layout.addWidget(self.scroll)
        layout.addWidget(buttons)
        self.fit_button.toggled.connect(self._update_image)
        self.actual_button.clicked.connect(lambda: self.set_scale(1.0))
        self.zoom_out_button.clicked.connect(lambda: self.set_scale(self.scale / 1.25))
        self.zoom_in_button.clicked.connect(lambda: self.set_scale(self.scale * 1.25))
        available = self.screen().availableGeometry()
        self.resize(min(1200, int(available.width() * .9)),
                    min(800, int(available.height() * .9)))
        self._update_image()

    def set_scale(self, scale):
        self.scale = max(.05, min(8.0, scale))
        self.fit_button.setChecked(False)
        self._update_image()

    def eventFilter(self, watched, event):
        if watched is self.scroll.viewport() and event.type() == QEvent.Type.Resize:
            if self.fit_button.isChecked():
                self._update_image()
        return super().eventFilter(watched, event)

    def _update_image(self):
        fit = self.fit_button.isChecked()
        policy = (Qt.ScrollBarPolicy.ScrollBarAlwaysOff if fit
                  else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll.setHorizontalScrollBarPolicy(policy)
        self.scroll.setVerticalScrollBarPolicy(policy)
        source = self.chart.pixmap().size()
        if fit:
            area = self.scroll.viewport().size()
            self.scale = min(1.0, max(1, area.width()) / source.width(),
                             max(1, area.height()) / source.height())
        self.chart.resize(QSize(max(1, int(source.width() * self.scale)),
                                max(1, int(source.height() * self.scale))))
        self.scale_label.setText(f"{self.scale:.0%}")
