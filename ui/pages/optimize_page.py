from pathlib import Path

from PySide6.QtWidgets import QCheckBox, QFileDialog, QGridLayout, QHBoxLayout, QLineEdit, QSpinBox

from core.models import SplitMode
from ui.dialogs.report_dialog import ReportDialog
from ui.pages.base_page import BasePage, open_path
from ui.state import AppState
from ui.widgets.action_button import ActionButton
from ui.widgets.card import Banner, Card, make_label
from ui.widgets.file_card import FileCard
from ui.widgets.file_drop_zone import FileDropZone
from ui.widgets.progress_panel import ProgressPanel
from ui.widgets.results_panel import ResultsPanel


class OptimizePage(BasePage):
    key = "optimize"

    def __init__(self, state: AppState, parent=None):
        super().__init__("Optimize Workbook", "Shrink embedded JPEG/PNG images while the workbook package stays intact and validated.", parent)
        self.state = state
        self.zone = FileDropZone("Drag and drop workbooks here")
        self.drop_zones = [self.zone]
        self.zone.browse_requested.connect(self.browse)
        self.file_card = FileCard()
        self.file_card.replace_requested.connect(self.browse)
        self.file_card.remove_requested.connect(state.clear_sources)
        self.btn_add = ActionButton("Add more workbooks...", "upload", "ghost")
        self.btn_add.clicked.connect(lambda: self.browse(append=True))
        self.banner = Banner("", "info")

        s = state.service.settings
        self.settings_card = Card("Optimization settings", "These apply to this run. Defaults come from Settings.")
        self.chk_optimize = QCheckBox("Optimize embedded images")
        self.chk_optimize.setChecked(s.optimize_images)
        self.chk_png = QCheckBox("Optimize PNG images (lossless)")
        self.chk_png.setChecked(s.optimize_png)
        self.maxdim = QSpinBox()
        self.maxdim.setRange(320, 8000)
        self.maxdim.setSuffix(" px")
        self.maxdim.setValue(s.max_dimension)
        self.maxdim.setToolTip("Images larger than this are scaled down (aspect ratio kept). Smaller images are never enlarged.")
        self.quality = QSpinBox()
        self.quality.setRange(30, 95)
        self.quality.setSuffix(" %")
        self.quality.setValue(s.jpeg_quality)
        self.quality.setToolTip("JPEG quality used when re-encoding. Lower = smaller file, more visible compression.")
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.addWidget(make_label("Maximum image dimension"), 0, 0)
        grid.addWidget(self.maxdim, 0, 1)
        grid.addWidget(make_label("JPEG quality"), 1, 0)
        grid.addWidget(self.quality, 1, 1)
        grid.setColumnStretch(2, 1)
        self.settings_card.add(self.chk_optimize)
        self.settings_card.add(self.chk_png)
        self.settings_card.add(grid)
        self.settings_card.add(make_label("Always on: transparency and colour profiles are preserved; the original workbook is never modified; "
                                          "only JPEG and PNG are re-encoded (other image types are kept unchanged).", "caption", wrap=True))

        self.out_card = Card("Output")
        row = QHBoxLayout()
        self.out_edit = QLineEdit()
        self.out_edit.setReadOnly(True)
        self.out_edit.setAccessibleName("Output folder")
        self.btn_out = ActionButton("Choose folder...", "folder-open", "secondary")
        self.btn_out_default = ActionButton("Use default", None, "ghost")
        self.btn_out.clicked.connect(self.choose_output)
        self.btn_out_default.clicked.connect(self.reset_output)
        row.addWidget(self.out_edit, 1)
        row.addWidget(self.btn_out)
        row.addWidget(self.btn_out_default)
        self.out_card.add(row)
        self.preview = make_label("", "muted", wrap=True)
        self.out_card.add(self.preview)

        actions = QHBoxLayout()
        self.btn_start = ActionButton("Start optimization", "play", "primary")
        self.btn_start.clicked.connect(self.start)
        self.btn_cancel = ActionButton("Cancel", "x", "secondary")
        self.btn_cancel.clicked.connect(state.cancel)
        self.btn_cancel.setVisible(False)
        actions.addWidget(self.btn_start)
        actions.addWidget(self.btn_cancel)
        actions.addStretch()

        self.progress = ProgressPanel()
        self.progress.setVisible(False)
        self.results = ResultsPanel()
        self.results.setVisible(False)
        self.results.open_folder.connect(self._open_folder)
        self.results.open_result.connect(self._open_result)
        self.results.view_report.connect(self._view_report)
        self.results.another.connect(self._another)

        for w in (self.zone, self.file_card, self.btn_add, self.banner, self.settings_card, self.out_card):
            self.body.addWidget(w)
        self.body.addLayout(actions)
        self.body.addWidget(self.progress)
        self.body.addWidget(self.results)
        self.finish_layout()

        state.sources_changed.connect(self.refresh)
        state.inspection_changed.connect(self.refresh)
        state.busy_changed.connect(lambda _b: self.refresh())
        state.progress.connect(self._on_progress)
        state.job_finished.connect(self._on_finished)
        state.settings_changed.connect(self._load_defaults)
        self.chk_optimize.toggled.connect(lambda _c: self.refresh())
        self.refresh()

    # ---- helpers -----------------------------------------------------------------
    def _load_defaults(self) -> None:
        if self.state.busy:
            return
        s = self.state.service.settings
        self.chk_optimize.setChecked(s.optimize_images)
        self.chk_png.setChecked(s.optimize_png)
        self.maxdim.setValue(s.max_dimension)
        self.quality.setValue(s.jpeg_quality)
        self.refresh()

    def browse(self, append: bool = False) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Select Excel workbooks", "", "Excel workbooks (*.xls *.xlsx *.xlsm)")
        if paths:
            self.state.set_sources(paths, append=append is True)

    def choose_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select output folder")
        if folder:
            self.state.output_dir_override = Path(folder)
            self.state.context_changed.emit()
            self.refresh()

    def reset_output(self) -> None:
        self.state.output_dir_override = None
        self.state.context_changed.emit()
        self.refresh()

    def _template(self):
        return self.state.service.build_template(
            mode=SplitMode.NONE, optimize=self.chk_optimize.isChecked(), quality=self.quality.value(),
            max_dimension=self.maxdim.value(), optimize_png=self.chk_png.isChecked())

    def refresh(self) -> None:
        st = self.state
        has = bool(st.sources)
        busy = st.busy or st.inspecting
        self.zone.setVisible(not has)
        self.file_card.setVisible(has)
        self.btn_add.setVisible(has)
        if len(st.sources) > 1:
            self.file_card.show_queue(st.sources)
        elif has and st.inspection is not None:
            self.file_card.show_inspection(st.inspection)
        elif has:
            self.file_card.show_checking(st.sources[0])
        for w in (self.file_card.btn_replace, self.file_card.btn_remove, self.btn_add, self.btn_out, self.btn_out_default,
                  self.chk_optimize, self.chk_png, self.maxdim, self.quality):
            w.setEnabled(not st.busy)
        self.chk_png.setEnabled(not st.busy and self.chk_optimize.isChecked())
        self.maxdim.setEnabled(not st.busy and self.chk_optimize.isChecked())
        self.quality.setEnabled(not st.busy and self.chk_optimize.isChecked())
        out = st.effective_output_dir
        self.out_edit.setText(str(out) if out else "")
        self.out_edit.setPlaceholderText("Default: an 'optimized' folder next to each workbook")
        if has:
            ext = st.inspection.ext if (st.inspection and len(st.sources) == 1) else ".xlsx"
            plans = st.service.preview_outputs(st.sources[0], out, SplitMode.NONE, [], ext)
            suffix = f" (and {len(st.sources) - 1} more)" if len(st.sources) > 1 else ""
            self.preview.setText(f"Output file: {plans[0].path.name}{suffix}. Existing files are never replaced without asking.")
        else:
            self.preview.setText("Select a workbook to see the output file name.")
        info_bad = st.inspection is not None and not st.inspection.ok and len(st.sources) == 1
        if not self.chk_optimize.isChecked():
            self.banner.set_text("Image optimization is off: the workbook will only be validated and copied.")
            self.banner.setVisible(True)
        elif info_bad:
            self.banner.set_text(st.inspection.message + ("  " + st.inspection.hint if st.inspection.hint else ""))
            self.banner.setVisible(True)
        else:
            self.banner.setVisible(False)
        self.btn_start.setEnabled(st.can_start() and not info_bad)
        self.btn_start.setToolTip("" if self.btn_start.isEnabled() else "Select a valid workbook first.")
        self.btn_cancel.setVisible(st.busy and st.job_owner == self.key)
        for z in self.drop_zones:
            z.setEnabled(not st.busy)

    # ---- run ---------------------------------------------------------------------
    def start(self) -> None:
        if self.state.start_job(self._template(), self.key):
            self.results.setVisible(False)
            self.progress.setVisible(True)
            self.progress.start(self.state.sources[0].name if len(self.state.sources) == 1 else f"{len(self.state.sources)} workbooks",
                                self.chk_optimize.isChecked())
            self.refresh()

    def _on_progress(self, pct: int, msg: str) -> None:
        if self.state.job_owner == self.key:
            self.progress.update_progress(pct, msg)

    def _on_finished(self, reports, owner: str) -> None:
        if owner != self.key:
            return
        outputs = [o for r in reports for o in r.outputs]
        self.progress.finish(bool(outputs) and all(o.validated for o in outputs))
        self.progress.setVisible(False)
        self.results.show_reports(reports)
        self.results.setVisible(True)
        self.refresh()

    def _first_output(self):
        for r in self.state.last_reports:
            if r.outputs:
                return Path(r.outputs[0].path)
        return None

    def _open_folder(self) -> None:
        out = self._first_output()
        open_path(out.parent if out else (self.state.effective_output_dir or "."))

    def _open_result(self) -> None:
        out = self._first_output()
        if out:
            open_path(out)

    def _view_report(self) -> None:
        text = "\n\n".join(r.to_text() for r in self.state.last_reports)
        path = next((r.report_path for r in self.state.last_reports if r.report_path), "")
        ReportDialog(self, "Processing report", text, path).exec()

    def _another(self) -> None:
        self.results.setVisible(False)
        self.state.clear_sources()
