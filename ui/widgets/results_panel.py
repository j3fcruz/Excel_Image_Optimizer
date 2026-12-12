from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QPlainTextEdit

from core.batch import overall_status
from core.models import ProcessingReport, Status
from ui.widgets.action_button import ActionButton
from ui.widgets.card import Card, make_label
from ui.widgets.file_card import human_size
from ui.widgets.status_badge import StatusBadge

OK = (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS)


class ResultsPanel(Card):
    open_folder = Signal()
    open_result = Signal()
    view_report = Signal()
    another = Signal()

    def __init__(self, parent=None):
        super().__init__("Results", parent=parent)
        self.badge = StatusBadge("Ready", "neutral")
        self.headline = make_label("", wrap=True)
        head = QHBoxLayout()
        head.addWidget(self.badge)
        head.addWidget(self.headline, 1)
        self.add(head)
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        self._cells: dict[str, object] = {}
        for i, key in enumerate(("Output", "Original size", "Result size", "Savings", "Images optimized", "Images kept as-is", "Validation", "Source file")):
            grid.addWidget(make_label(key, "caption"), (i // 4) * 2, i % 4)
            value = make_label("-", wrap=True)
            self._cells[key] = value
            grid.addWidget(value, (i // 4) * 2 + 1, i % 4)
        self.add(grid)
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setMaximumHeight(150)
        self.add(self.notes)
        row = QHBoxLayout()
        self.btn_folder = ActionButton("Open output folder", "folder-open", "secondary")
        self.btn_open = ActionButton("Open result", "external-link", "secondary")
        self.btn_report = ActionButton("View processing report", "file-text", "secondary")
        self.btn_again = ActionButton("Process another file", "refresh", "primary")
        self.btn_folder.clicked.connect(self.open_folder.emit)
        self.btn_open.clicked.connect(self.open_result.emit)
        self.btn_report.clicked.connect(self.view_report.emit)
        self.btn_again.clicked.connect(self.another.emit)
        for b in (self.btn_folder, self.btn_open, self.btn_report, self.btn_again):
            row.addWidget(b)
        row.addStretch()
        self.add(row)

    def show_reports(self, reports: list[ProcessingReport]) -> None:
        status = overall_status(reports)
        self.badge.set_status(status.value)
        ok = [r for r in reports if r.status in OK]
        outputs = [o for r in ok for o in r.outputs]
        src = sum(r.source_size for r in ok)
        res = sum(r.output_size for r in ok)
        self.headline.setText(f"{len(ok)} of {len(reports)} workbook(s) processed and validated." if len(reports) > 1 else status.value)
        names = ", ".join(Path(o.path).name for o in outputs[:3]) + (f" (+{len(outputs) - 3} more)" if len(outputs) > 3 else "")
        single_optimize = len(outputs) == 1 and len(ok) == 1
        saved = src - res
        self._cells["Output"].setText(names or "none published")
        self._cells["Original size"].setText(human_size(src) if ok else "-")
        self._cells["Result size"].setText(human_size(res) if ok else "-")
        self._cells["Savings"].setText(
            (f"{human_size(abs(saved))} ({abs(saved) / src * 100:.1f}%)" if saved > 0 else "No reduction") if single_optimize and src else "n/a (multiple outputs)")
        self._cells["Images optimized"].setText(str(sum(r.images_optimized for r in ok)))
        self._cells["Images kept as-is"].setText(str(sum(r.images_kept for r in ok)))
        validated = bool(outputs) and all(o.validated for o in outputs)
        self._cells["Validation"].setText("Passed (structure, relationships, images, reopen)" if validated and status in OK else "Not passed")
        self._cells["Source file"].setText("Unchanged" if ok and all(r.source_unchanged for r in ok) else "-")
        lines = []
        for r in reports:
            prefix = f"{Path(r.source).name}: " if len(reports) > 1 else ""
            if r.error:
                lines.append(f"{prefix}ERROR [{r.failed_stage}] {r.error}")
                if r.error_hint:
                    lines.append(f"{prefix}What to do: {r.error_hint}")
            lines += [f"{prefix}Warning: {w}" for w in r.warnings]
            lines += [f"{prefix}Note: {w}" for w in r.limitations]
        self.notes.setPlainText("\n".join(lines) or "No warnings or errors.")
        self.btn_open.setEnabled(bool(outputs))
        self.btn_folder.setEnabled(bool(outputs) or any(r.report_path for r in reports))
