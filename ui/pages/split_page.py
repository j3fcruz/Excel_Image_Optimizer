from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QRadioButton, QCheckBox

from core.models import SplitMode
from ui.dialogs.report_dialog import ReportDialog
from ui.pages.base_page import BasePage, open_path
from ui.state import AppState
from ui.widgets.action_button import ActionButton
from ui.widgets.card import Banner, Card, make_label
from ui.widgets.data_table import DataTable
from ui.widgets.file_card import FileCard, human_size
from ui.widgets.file_drop_zone import FileDropZone
from ui.widgets.progress_panel import ProgressPanel
from ui.widgets.results_panel import ResultsPanel

MODE_TEXT = {
    SplitMode.INDEPENDENT: ("Independent files: each output contains ONLY its own worksheet; the other worksheets are physically removed. "
                            "A sheet is refused (with the reason) if anything depends on other sheets: formulas, names, charts, hyperlinks, "
                            "external links, pivots, embedded objects or VBA."),
    SplitMode.HIDDEN: ("Hidden-sheet files: each output still contains ALL worksheets; the other sheets are only hidden and can be unhidden in Excel. "
                       "These are NOT independent workbooks. Use this when sheets depend on each other."),
}


class SplitPage(BasePage):
    key = "split"

    def __init__(self, state: AppState, parent=None):
        super().__init__("Split Workbook", "Create one workbook per worksheet. Every output is validated on its own before it is published.", parent)
        self.state = state
        self.zone = FileDropZone("Drag and drop one workbook here")
        self.drop_zones = [self.zone]
        self.zone.browse_requested.connect(self.browse)
        self.file_card = FileCard()
        self.file_card.replace_requested.connect(self.browse)
        self.file_card.remove_requested.connect(state.clear_sources)
        self.banner = Banner("", "warning", "triangle-alert")

        self.mode_card = Card("Split method")
        self.rb_independent = QRadioButton("Independent files (other sheets removed, only when safe)")
        self.rb_hidden = QRadioButton("Hidden-sheet files (all sheets kept, others hidden)")
        self.rb_independent.setChecked(True)          # same default as v2.0.3/v2.1.0
        self.mode_text = make_label(MODE_TEXT[SplitMode.INDEPENDENT], "muted", wrap=True)
        for w in (self.rb_independent, self.rb_hidden, self.mode_text):
            self.mode_card.add(w)
        self.rb_independent.toggled.connect(self.refresh)
        self.rb_hidden.toggled.connect(self.refresh)

        self.sheet_card = Card("Worksheets", "Hidden and very hidden sheets can be selected too.")
        self.sheets = QListWidget()
        self.sheets.setMinimumHeight(150)
        self.sheets.itemChanged.connect(lambda _i: self.refresh())
        self.sheet_count = make_label("", "caption")
        row = QHBoxLayout()
        self.btn_all = ActionButton("Select all", None, "secondary")
        self.btn_none = ActionButton("Deselect all", None, "secondary")
        self.btn_visible = ActionButton("Visible only", None, "ghost")
        self.btn_all.clicked.connect(lambda: self._set_all(True))
        self.btn_none.clicked.connect(lambda: self._set_all(False))
        self.btn_visible.clicked.connect(self._select_visible)
        for b in (self.btn_all, self.btn_none, self.btn_visible):
            row.addWidget(b)
        row.addStretch()
        self.sheet_card.add(self.sheets)
        self.sheet_card.add(self.sheet_count)
        self.sheet_card.add(row)

        self.chk_optimize = QCheckBox("Also optimize embedded images")
        self.chk_optimize.setToolTip("Uses the JPEG quality and maximum size from Settings")
        self.chk_optimize.setChecked(state.service.settings.optimize_images)

        self.out_card = Card("Output")
        orow = QHBoxLayout()
        self.out_edit = QLineEdit()
        self.out_edit.setReadOnly(True)
        self.out_edit.setAccessibleName("Output folder")
        self.btn_out = ActionButton("Choose folder...", "folder-open", "secondary")
        self.btn_out_default = ActionButton("Use default", None, "ghost")
        self.btn_out.clicked.connect(self.choose_output)
        self.btn_out_default.clicked.connect(self.reset_output)
        orow.addWidget(self.out_edit, 1)
        orow.addWidget(self.btn_out)
        orow.addWidget(self.btn_out_default)
        self.out_card.add(orow)
        self.out_card.add(make_label("Output file names (preview):", "caption"))
        self.preview = QListWidget()
        self.preview.setMinimumHeight(110)
        self.preview.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.out_card.add(self.preview)

        actions = QHBoxLayout()
        self.btn_start = ActionButton("Start split", "play", "primary")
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
        self.out_table = DataTable(["Output file", "Worksheet", "Size", "Validation"])
        self.out_table.setMinimumHeight(140)
        self.out_table.setVisible(False)

        for w in (self.zone, self.file_card, self.banner, self.mode_card, self.sheet_card, self.chk_optimize, self.out_card):
            self.body.addWidget(w)
        self.body.addLayout(actions)
        self.body.addWidget(self.progress)
        self.body.addWidget(self.results)
        self.body.addWidget(self.out_table)
        self.finish_layout()

        state.sources_changed.connect(self._rebuild_sheets)
        state.inspection_changed.connect(self._rebuild_sheets)
        state.busy_changed.connect(lambda _b: self.refresh())
        state.progress.connect(self._on_progress)
        state.job_finished.connect(self._on_finished)
        self._rebuild_sheets()

    # ---- helpers -----------------------------------------------------------------
    @property
    def mode(self) -> SplitMode:
        return SplitMode.INDEPENDENT if self.rb_independent.isChecked() else SplitMode.HIDDEN

    def browse(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Select an Excel workbook", "", "Excel workbooks (*.xls *.xlsx *.xlsm)")
        if paths:
            self.state.set_sources(paths)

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

    def _set_all(self, checked: bool) -> None:
        for i in range(self.sheets.count()):
            it = self.sheets.item(i)
            if it.flags() & Qt.ItemFlag.ItemIsEnabled:
                it.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)

    def _select_visible(self) -> None:
        for i in range(self.sheets.count()):
            it = self.sheets.item(i)
            it.setCheckState(Qt.CheckState.Checked if it.data(Qt.ItemDataRole.UserRole + 1) == "visible" else Qt.CheckState.Unchecked)

    def selected_sheets(self) -> list[str]:
        return [self.sheets.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.sheets.count())
                if self.sheets.item(i).checkState() == Qt.CheckState.Checked]

    def _rebuild_sheets(self) -> None:
        self.sheets.blockSignals(True)
        self.sheets.clear()
        info = self.state.inspection
        if info is not None and len(self.state.sources) == 1:
            for s in info.sheets:
                item = QListWidgetItem(f"{s.name}    [{s.state}]" + ("" if s.eligible else f"    ({s.kind}: not splittable)"))
                item.setData(Qt.ItemDataRole.UserRole, s.name)
                item.setData(Qt.ItemDataRole.UserRole + 1, s.state)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                if not s.eligible:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
                item.setCheckState(Qt.CheckState.Checked if s.eligible else Qt.CheckState.Unchecked)
                self.sheets.addItem(item)
        self.sheets.blockSignals(False)
        self.refresh()

    # ---- state -> widgets ----------------------------------------------------------
    def refresh(self) -> None:
        st = self.state
        n = len(st.sources)
        has = n > 0
        self.mode_text.setText(MODE_TEXT[self.mode])
        self.zone.setVisible(not has)
        self.file_card.setVisible(has)
        if n > 1:
            self.file_card.show_queue(st.sources)
        elif has and st.inspection is not None:
            self.file_card.show_inspection(st.inspection)
        elif has:
            self.file_card.show_checking(st.sources[0])
        problem = ""
        if n > 1:
            problem = "Splitting works on one workbook at a time. Remove the extra workbooks (use Optimize Workbook for batches)."
        elif has and st.inspection is not None and not st.inspection.ok:
            problem = st.inspection.message + ("  " + st.inspection.hint if st.inspection.hint else "")
        elif has and st.inspection is not None and st.inspection.macro and self.mode == SplitMode.INDEPENDENT:
            problem = "This macro-enabled workbook cannot be split into independent files (VBA). Choose the hidden-sheet method."
        self.banner.setVisible(bool(problem))
        self.banner.set_text(problem)
        xls = has and st.inspection is not None and st.inspection.fmt == "xls"
        self.sheet_card.setVisible(has and n == 1)
        sel = self.selected_sheets()
        total = self.sheets.count()
        self.sheet_count.setText("Legacy XLS: worksheets are discovered after conversion; all eligible worksheets will be exported."
                                 if xls else f"{len(sel)} of {total} worksheet(s) selected.")
        for w in (self.sheets, self.btn_all, self.btn_none, self.btn_visible):
            w.setEnabled(not st.busy and not xls)
        for w in (self.rb_independent, self.rb_hidden, self.chk_optimize, self.btn_out, self.btn_out_default,
                  self.file_card.btn_replace, self.file_card.btn_remove):
            w.setEnabled(not st.busy)
        out = st.effective_output_dir
        self.out_edit.setText(str(out) if out else "")
        self.out_edit.setPlaceholderText("Default: an 'optimized' folder next to the workbook")
        self.preview.clear()
        if has and n == 1 and out and st.inspection is not None and (sel or xls):
            if xls:
                self.preview.addItem("File names are known after conversion: <workbook>_<sheet>.xlsx")
            else:
                for plan in st.service.preview_outputs(st.sources[0], out, self.mode, sel, st.inspection.ext):
                    note = "   (exists - you will be asked before it is replaced)" if plan.path.exists() else ""
                    self.preview.addItem(f"{plan.sheet}  ->  {plan.path.name}{note}")
        else:
            self.preview.addItem("Select a workbook and at least one worksheet to preview the output files.")
        ready = has and n == 1 and not problem and (bool(sel) or xls)
        self.btn_start.setEnabled(bool(ready and st.can_start()))
        self.btn_start.setToolTip("" if self.btn_start.isEnabled() else "Select one valid workbook and at least one worksheet.")
        self.btn_cancel.setVisible(st.busy and st.job_owner == self.key)

    # ---- run ---------------------------------------------------------------------
    def start(self) -> None:
        st = self.state
        sheets = None if (st.inspection is not None and st.inspection.fmt == "xls") else self.selected_sheets()
        s = st.service.settings
        template = st.service.build_template(mode=self.mode, optimize=self.chk_optimize.isChecked(), quality=s.jpeg_quality,
                                             max_dimension=s.max_dimension, optimize_png=s.optimize_png, sheets=sheets)
        if st.start_job(template, self.key):
            self.results.setVisible(False)
            self.out_table.setVisible(False)
            self.progress.setVisible(True)
            self.progress.start(st.sources[0].name, self.chk_optimize.isChecked())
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
        self.out_table.set_rows([[(Path(o.path).name, Path(o.path).name.lower()), (o.sheet or "-", o.sheet.lower()), (human_size(o.size), o.size),
                                  ("Passed" if o.validated else "Not passed", int(o.validated))] for o in outputs])
        self.out_table.setVisible(bool(outputs))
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
        ReportDialog(self, "Processing report", text, next((r.report_path for r in self.state.last_reports if r.report_path), "")).exec()

    def _another(self) -> None:
        self.results.setVisible(False)
        self.out_table.setVisible(False)
        self.state.clear_sources()
