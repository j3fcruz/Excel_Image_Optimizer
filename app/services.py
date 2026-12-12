"""Service layer between the UI and the processing engine (no Qt imports).

The UI never builds pipeline options or touches core modules directly; this keeps every
button wired to a real backend capability and makes the logic testable without a display.
"""
from __future__ import annotations

import datetime as dt
import platform
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from app.constants import APP_VERSION, BUILD_ID, PUBLISHER, SUPPORTED_INPUTS
from app.paths import log_dir
from core.batch import BatchRunner
from core.conversion_service import conversion_backends
from core.history_store import HistoryRecord, HistoryStore
from core.models import ProcessingOptions, ProcessingReport, SplitMode, Status
from core.output_planner import PlannedOutput, plan_outputs
from core.settings_store import SettingsStore
from core.workbook_inspector import inspect_workbook
from core.xlsx_validator import validate_xlsx
from utils.cancel import CancelToken
from utils.env_check import dependency_versions
from utils.validation_utils import detect_format

OP_OPTIMIZE = "Optimize"
OP_SPLIT_HIDDEN = "Split (other sheets hidden)"
OP_SPLIT_INDEPENDENT = "Split (independent files)"


@dataclass
class SheetRow:
    name: str
    state: str
    kind: str

    @property
    def eligible(self) -> bool:
        return self.kind == "worksheet"


@dataclass
class SourceInspection:
    path: Path
    fmt: str = ""
    size: int = 0
    ok: bool = False
    message: str = ""
    hint: str = ""
    sheets: list[SheetRow] = field(default_factory=list)
    images: int = 0
    macro: bool = False
    needs_converter: bool = False
    converter_available: bool = True
    ext: str = ".xlsx"


def operation_label(mode: SplitMode) -> str:
    return {SplitMode.NONE: OP_OPTIMIZE, SplitMode.HIDDEN: OP_SPLIT_HIDDEN, SplitMode.INDEPENDENT: OP_SPLIT_INDEPENDENT}[mode]


class ProcessingService:
    def __init__(self, settings: SettingsStore, history: HistoryStore):
        self.settings_store = settings
        self.history = history

    # ---- helpers -----------------------------------------------------------------
    @property
    def settings(self):
        return self.settings_store.settings

    def output_dir_for(self, source: Path, override: Optional[Path] = None) -> Path:
        if override:
            return Path(override)
        if self.settings.default_output_dir:
            return Path(self.settings.default_output_dir)
        return Path(source).parent / "optimized"

    def inspect(self, path: Path) -> SourceInspection:
        """Cheap, read-only look at a workbook (package checks + sheet list). Never raises."""
        path = Path(path)
        info = SourceInspection(path=path)
        try:
            info.size = path.stat().st_size
            info.fmt = detect_format(path)
        except Exception as exc:  # noqa: BLE001 - message goes to the user
            info.message = str(exc)
            info.hint = getattr(exc, "hint", "")
            return info
        if info.fmt == "xls":
            info.needs_converter = True
            info.converter_available = any(conversion_backends().values())
            info.ok = info.converter_available
            info.message = ("Legacy XLS workbook: worksheets are discovered after conversion."
                            if info.converter_available else
                            "Legacy XLS workbook: install LibreOffice or Microsoft Excel to convert it (or save it as .xlsx).")
            return info
        rep = validate_xlsx(path, decode_images=False, reopen=False)
        if not rep.ok:
            info.message = "Package check failed: " + rep.summary()
            info.hint = "The workbook may be damaged. Open it in Excel and save a copy."
            return info
        wb = inspect_workbook(path)
        info.sheets = [SheetRow(s.name, s.state, s.kind) for s in wb.sheets]
        info.images = wb.features.get("media", 0)
        info.macro = wb.macro_enabled
        info.ext = ".xlsm" if wb.macro_enabled else ".xlsx"
        info.ok = True
        info.message = "Valid package"
        return info

    def preview_outputs(self, source: Path, output_dir: Path, mode: SplitMode, sheet_names: list[str], ext: str = ".xlsx") -> list[PlannedOutput]:
        return plan_outputs(source, output_dir, mode, sheet_names, self.settings.output_suffix, None, ext)

    def build_template(self, *, mode: SplitMode, optimize: bool, quality: int, max_dimension: int, optimize_png: bool,
                       sheets: Optional[list[str]] = None, allow_overwrite: bool = False) -> ProcessingOptions:
        s = self.settings
        return ProcessingOptions(
            source=Path("."), output_dir=Path("."), quality=quality, max_dimension=max_dimension, optimize_images=optimize,
            split_mode=mode, sheets=sheets, allow_overwrite=allow_overwrite, native_check=s.native_check,
            output_suffix=s.output_suffix, optimize_png=optimize_png, write_report=s.write_report)

    def run_batch(self, template: ProcessingOptions, sources: list[Path], output_dir: Optional[Path],
                  progress: Optional[Callable[[int, str], None]], cancel: CancelToken) -> list[ProcessingReport]:
        runner = BatchRunner(template, sources, output_dir=output_dir if output_dir else None, progress=progress, cancel=cancel)
        # Per-source default folder follows the saved default when no explicit folder was chosen.
        if output_dir is None and self.settings.default_output_dir:
            runner.output_dir = Path(self.settings.default_output_dir)
        reports = runner.run()
        for rep in reports:
            if rep.status != Status.CANCELLED or rep.stages:
                self.record(rep, operation_label(template.split_mode), runner.output_dir or Path(rep.source).parent / "optimized")
        return reports

    def record(self, rep: ProcessingReport, operation: str, output_dir: Path) -> None:
        single = operation == OP_OPTIMIZE and len(rep.outputs) == 1 and rep.status in (Status.COMPLETED, Status.COMPLETED_WITH_WARNINGS)
        out_dir = str(Path(rep.outputs[0].path).parent) if rep.outputs else str(output_dir)
        self.history.add(HistoryRecord(
            when=dt.datetime.now().isoformat(timespec="seconds"), source_name=Path(rep.source).name, source_path=rep.source,
            operation=operation, status=rep.status.value, output_names=[Path(o.path).name for o in rep.outputs], output_dir=out_dir,
            original_size=rep.source_size, result_size=rep.output_size,
            savings=(rep.source_size - rep.output_size) if single else None,
            validated=bool(rep.outputs) and all(o.validated for o in rep.outputs),
            images_optimized=rep.images_optimized, images_kept=rep.images_kept,
            report_path=rep.report_path, report_text=rep.to_text()))

    def dependency_info(self) -> dict[str, str]:
        versions = dependency_versions()
        backends = conversion_backends()
        return {
            "Application version": APP_VERSION,
            "Build": "not assigned (source distribution)" if BUILD_ID == "source" else BUILD_ID,
            "Publisher": "PatronHubDevs IT Services",
            "Python": platform.python_version(),
            "PySide6": versions.get("PySide6", "unknown"),
            "Pillow": versions.get("Pillow", "unknown"),
            "lxml": versions.get("lxml", "unknown"),
            "openpyxl": versions.get("openpyxl", "unknown"),
            "LibreOffice (.xls conversion)": "found" if backends.get("libreoffice") else "not found",
            "Microsoft Excel (.xls fallback, unverified)": "found" if backends.get("excel_com") else "not found",
            "Supported formats": ", ".join(sorted(e.upper().lstrip(".") for e in SUPPORTED_INPUTS)),
            "Log folder": str(log_dir()),
        }

    def statistics(self) -> dict:
        records = self.history.all()
        done = [r for r in records if r.status in (Status.COMPLETED.value, Status.COMPLETED_WITH_WARNINGS.value)]
        return {
            "runs": len(records),
            "completed": len(done),
            "saved_bytes": sum(r.savings or 0 for r in done if (r.savings or 0) > 0),
            "images_optimized": sum(r.images_optimized for r in done),
            "last": records[0] if records else None,
        }
