from pathlib import Path

from PySide6.QtWidgets import QCheckBox, QFileDialog, QGridLayout, QHBoxLayout, QLineEdit, QRadioButton, QSpinBox

from app.paths import log_dir
from ui.dialogs.confirmation_dialog import confirm
from ui.pages.base_page import BasePage, open_path
from ui.state import AppState
from ui.widgets.action_button import ActionButton
from ui.widgets.card import clear_layout, Card, make_label


class SettingsPage(BasePage):
    key = "settings"

    def __init__(self, state: AppState, parent=None):
        super().__init__("Settings", "Changes are saved immediately and apply to new runs.", parent)
        self.state = state
        self._loading = False

        ap = Card("Appearance")
        self.rb = {"light": QRadioButton("Light (default)"), "dark": QRadioButton("Dark"), "system": QRadioButton("Follow the Windows setting")}
        for mode, rb in self.rb.items():
            ap.add(rb)
            rb.toggled.connect(lambda checked, m=mode: checked and self._save(theme=m))
        self.body.addWidget(ap)

        pr = Card("Processing", "Defaults for new runs. You can still change them per run on the Optimize page.")
        orow = QHBoxLayout()
        self.out_edit = QLineEdit()
        self.out_edit.setReadOnly(True)
        self.out_edit.setPlaceholderText("Default: an 'optimized' folder next to each workbook")
        self.out_edit.setAccessibleName("Default output folder")
        b1 = ActionButton("Choose folder...", "folder-open", "secondary")
        b2 = ActionButton("Use default", None, "ghost")
        b1.clicked.connect(self._choose_output)
        b2.clicked.connect(lambda: self._save(default_output_dir=""))
        orow.addWidget(self.out_edit, 1)
        orow.addWidget(b1)
        orow.addWidget(b2)
        pr.add(orow)
        self.chk_optimize = QCheckBox("Optimize embedded images by default")
        self.chk_png = QCheckBox("Optimize PNG images by default")
        self.quality = QSpinBox()
        self.quality.setRange(30, 95)
        self.quality.setSuffix(" %")
        self.maxdim = QSpinBox()
        self.maxdim.setRange(320, 8000)
        self.maxdim.setSuffix(" px")
        for sp in (self.quality, self.maxdim):
            sp.setMinimumWidth(118)
            sp.setMaximumWidth(150)
        self.suffix = QLineEdit()
        self.suffix.setMaximumWidth(220)
        self.suffix.setPlaceholderText("_optimized")
        self.suffix.setAccessibleName("Output file name suffix")
        self.suffix.setToolTip("Added to the workbook name for optimized output, e.g. Report_optimized.xlsx. Must not be empty when the output folder is the source folder.")
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.addWidget(make_label("JPEG quality"), 0, 0)
        grid.addWidget(self.quality, 0, 1)
        grid.addWidget(make_label("Maximum image dimension"), 1, 0)
        grid.addWidget(self.maxdim, 1, 1)
        grid.addWidget(make_label("Output file name suffix"), 2, 0)
        grid.addWidget(self.suffix, 2, 1)
        grid.setColumnStretch(2, 1)
        pr.add(self.chk_optimize)
        pr.add(self.chk_png)
        pr.add(grid)
        self.body.addWidget(pr)

        va = Card("Validation and logging")
        self.chk_native = QCheckBox("Test-load outputs in LibreOffice (if installed)")
        self.chk_report = QCheckBox("Write a JSON report next to each output")
        va.add(self.chk_native)
        va.add(make_label("LibreOffice is more tolerant than Excel: a pass is a useful extra check, not proof that Excel opens the file.", "caption", wrap=True))
        va.add(self.chk_report)
        va.add(make_label("Always on: structural validation of every output, original-vs-output preservation checks, and a confirmation before any existing file is replaced.", "caption", wrap=True))
        self.body.addWidget(va)

        ab = Card("Application")
        self.info_grid = QGridLayout()
        self.info_grid.setHorizontalSpacing(16)
        ab.add(self.info_grid)
        row = QHBoxLayout()
        self.btn_logs = ActionButton("Open log folder", "folder-open", "secondary")
        self.btn_reset = ActionButton("Reset all settings...", "refresh", "danger")
        self.btn_logs.clicked.connect(lambda: open_path(log_dir()))
        self.btn_reset.clicked.connect(self._reset)
        row.addWidget(self.btn_logs)
        row.addStretch()
        row.addWidget(self.btn_reset)
        ab.add(row)
        self.body.addWidget(ab)
        self.finish_layout()

        self.chk_optimize.toggled.connect(lambda v: self._save(optimize_images=v))
        self.chk_png.toggled.connect(lambda v: self._save(optimize_png=v))
        self.chk_native.toggled.connect(lambda v: self._save(native_check=v))
        self.chk_report.toggled.connect(lambda v: self._save(write_report=v))
        self.quality.editingFinished.connect(lambda: self._save(jpeg_quality=self.quality.value()))
        self.maxdim.editingFinished.connect(lambda: self._save(max_dimension=self.maxdim.value()))
        self.suffix.editingFinished.connect(lambda: self._save(output_suffix=self.suffix.text()))
        state.settings_changed.connect(self.load)
        self.load()

    def load(self) -> None:
        s = self.state.service.settings
        self._loading = True
        self.rb[s.theme].setChecked(True)
        self.out_edit.setText(s.default_output_dir)
        self.chk_optimize.setChecked(s.optimize_images)
        self.chk_png.setChecked(s.optimize_png)
        self.quality.setValue(s.jpeg_quality)
        self.maxdim.setValue(s.max_dimension)
        self.suffix.setText(s.output_suffix)
        self.chk_native.setChecked(s.native_check)
        self.chk_report.setChecked(s.write_report)
        self._loading = False
        clear_layout(self.info_grid)
        for i, (k, v) in enumerate(self.state.service.dependency_info().items()):
            self.info_grid.addWidget(make_label(k, "muted"), i, 0)
            self.info_grid.addWidget(make_label(str(v), wrap=True), i, 1)

    def _save(self, **changes) -> None:
        if self._loading:
            return
        self.state.update_settings(**changes)

    def _choose_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select default output folder", self.out_edit.text() or "")
        if folder:
            self._save(default_output_dir=str(Path(folder)))

    def _reset(self) -> None:
        if confirm(self, "Reset settings", "Reset every setting to its default value? History and output files are not affected.", "Reset settings", destructive=True):
            self.state.reset_settings()
            self.state.notify.emit("success", "Settings were reset to the defaults.")
