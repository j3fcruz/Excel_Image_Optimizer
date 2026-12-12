"""Deterministic, transactional processing pipeline.

Order: validate input -> preflight -> (convert) -> validate -> inspect -> plan outputs ->
optimise -> preservation check -> split -> preservation check -> validate every output ->
atomic publish (with rollback) -> verify the source is unchanged.
Success is reported only after every required validation has passed.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Callable, Optional

from app.exceptions import (
    CancelledError, InputValidationError, OptimizerError, OutputExistsError, SplitError,
    SplitNotSafeError, ValidationFailedError,
)
from core.conversion_service import CONVERSION_LIMITATIONS, convert_xls_to_xlsx
from core.file_manager import StagingArea, check_outputs, publish
from core.image_optimizer import optimize_package_images
from core.models import OutputRecord, ProcessingOptions, ProcessingReport, SplitMode, Status
from core.output_planner import plan_outputs
from core.preflight import ensure_disk_space, ensure_output_dir_writable, ensure_path_lengths, required_bytes
from core.structure_compare import compare_preservation
from core.workbook_inspector import inspect_workbook
from core.workbook_splitter import split_hidden, split_independent
from core.xlsx_validator import validate_xlsx
from utils.cancel import CancelToken
from utils.file_utils import rewrite_zip, sha256_file
from utils.logging_config import get_logger
from utils.validation_utils import detect_format

log = get_logger("pipeline")
ProgressCb = Callable[[int, str], None]


class ProcessingPipeline:
    def __init__(self, options: ProcessingOptions, progress: Optional[ProgressCb] = None, cancel: Optional[CancelToken] = None):
        self.o = options
        self._progress = progress or (lambda p, m: None)
        self.cancel = cancel or CancelToken()
        self.report = ProcessingReport(source=str(options.source))

    def _p(self, pct: int, msg: str) -> None:
        self.cancel.raise_if_cancelled()
        self._progress(pct, msg)

    def _validate(self, path: Path, stage: str, *, decode_images=True, native=False, ext: Optional[str] = None):
        rep = validate_xlsx(path, decode_images=decode_images, native=native, expected_ext=ext)
        for nv in (rep.not_verified if stage == "validate_output" else []):
            if nv not in self.report.not_verified:
                self.report.not_verified.append(nv)
        if not rep.ok:
            raise ValidationFailedError(f"{stage} failed: {rep.summary()}", rep, stage=stage)
        for w in rep.warnings:
            self.report.warnings.append(f"{stage}: [{w.code}] {w.message}" + (f" ({w.part})" if w.part else ""))
        return rep

    def _preserve(self, original: Path, output: Path, mode: str, stage: str) -> None:
        rep = compare_preservation(original, output, mode)
        if not rep.ok:
            raise ValidationFailedError(f"{stage} failed: {rep.summary()}", rep, stage=stage)

    def run(self) -> ProcessingReport:
        r, o = self.report, self.o
        staging: Optional[StagingArea] = None
        try:
            try:
                from utils.env_check import diagnostics
                r.environment = diagnostics()
            except Exception:  # noqa: BLE001 - diagnostics must never block processing
                pass
            src = Path(o.source)
            self._p(2, "Validating input")
            fmt = detect_format(src)                         # signature, encryption, unsupported types
            r.source_size = src.stat().st_size
            if (src.suffix.lower() == ".xls") != (fmt == "xls"):
                r.warnings.append(f"File extension '{src.suffix}' does not match its content; processed as {fmt.upper()} content.")
            r.source_sha256_before = sha256_file(src)
            r.stages.append("validate_input")

            out_dir = Path(o.output_dir)
            ensure_output_dir_writable(out_dir)
            staging = StagingArea(out_dir)
            r.stages.append("preflight_output_dir")

            work = src
            if fmt == "xls":
                self._p(8, "Converting XLS to XLSX")
                ensure_disk_space(out_dir, required_bytes(r.source_size, "none", 1, True))
                conv = convert_xls_to_xlsx(src, staging.path)
                work = conv.output
                r.conversion_backend = conv.backend
                r.warnings.extend(conv.warnings)
                r.limitations.extend(CONVERSION_LIMITATIONS)
                r.stages.append("convert")
                self._validate(work, "validate_converted", decode_images=False)
                r.stages.append("validate_converted")
            else:
                self._validate(work, "validate_input_package", decode_images=False)

            self._p(25, "Inspecting workbook")
            info = inspect_workbook(work)
            r.stages.append("inspect")
            r.sheets_detected = len([s for s in info.sheets if s.kind == "worksheet"])
            r.sheets_visible = sum(1 for s in info.sheets if s.kind == "worksheet" and s.state == "visible")
            r.sheets_hidden = sum(1 for s in info.sheets if s.kind == "worksheet" and s.state == "hidden")
            r.sheets_very_hidden = sum(1 for s in info.sheets if s.kind == "worksheet" and s.state == "veryHidden")
            ext = ".xlsm" if info.macro_enabled else ".xlsx"
            if info.macro_enabled:
                r.limitations.append("Macro-enabled workbook: the VBA project is preserved byte-for-byte and never executed; "
                                     "output keeps the .xlsm extension. Independent split is not available for macro workbooks.")
            if info.features.get("charts") or info.features.get("pivot_tables") or info.features.get("external_links"):
                r.limitations.append("Workbook contains charts/pivots/external links; they are copied byte-for-byte and not modified.")

            targets: list[str] = []
            if o.split_mode != SplitMode.NONE:
                eligible = [s for s in info.sheets if s.kind == "worksheet"]
                targets = [s.name for s in eligible if o.sheets is None or s.name in o.sheets]
                r.sheets_selected = len(targets)
                if not targets:
                    raise SplitError("No sheets selected for splitting.", hint="Select at least one worksheet.")
            planned = plan_outputs(src, out_dir, o.split_mode, targets, o.output_suffix, o.output_file, ext)
            finals = [p.path for p in planned]
            try:
                check_outputs(finals, src, o.allow_overwrite)
            except OutputExistsError as exc:
                r.existing_outputs = exc.paths
                raise
            ensure_path_lengths(finals + [staging.path / f"previous_{len(finals)}_{finals[0].name}"])
            ensure_disk_space(out_dir, required_bytes(r.source_size, o.split_mode.value, len(finals), False))
            r.stages.append("plan_outputs")

            master = staging.path / f"master{ext}"
            if o.optimize_images:
                self._p(35, "Optimising images")
                summary = optimize_package_images(
                    work, master, o.quality, o.max_dimension,
                    lambda i, n: self._p(35 + int(25 * i / max(n, 1)), "Optimising images"), optimize_png=o.optimize_png)
                r.images_total = len(summary.images)
                r.images_optimized = summary.optimized
                r.images_kept = summary.kept
                for img in summary.images:
                    r.image_reasons[img.reason] = r.image_reasons.get(img.reason, 0) + 1
                big = sorted((i for i in summary.images if not i.changed), key=lambda i: -i.original_bytes)[:5]
                r.largest_kept_images = [f"{i.part.rsplit('/', 1)[-1]} {i.original_bytes:,} B - {i.reason}" for i in big]
                for prob in summary.problems:
                    r.warnings.append(f"Image kept unchanged ({prob.reason}): {prob.part}")
                r.stages.append("optimize")
                self._validate(master, "validate_optimized", ext=ext)
                self._preserve(work, master, "optimize", "preservation_optimized")
                r.stages.append("validate_optimized")
            else:
                rewrite_zip(work, master)
                r.stages.append("repackage")
                self._validate(master, "validate_repackaged", ext=ext)
                self._preserve(work, master, "repackage", "preservation_repackaged")

            staged: list[tuple[Path, Path, str]] = []
            if o.split_mode == SplitMode.NONE:
                out = staging.path / f"out_0{ext}"
                master.replace(out)
                staged.append((out, finals[0], ""))
            else:
                if o.split_mode == SplitMode.HIDDEN:
                    r.limitations.append("HIDDEN split: other sheets remain inside each file (hidden). The files are not independent.")
                for i, (sheet, final) in enumerate(zip(targets, finals)):
                    self._p(65 + int(25 * i / len(targets)), f"Creating workbook {i + 1}/{len(targets)}")
                    out = staging.path / f"out_{i}{ext}"
                    try:
                        if o.split_mode == SplitMode.HIDDEN:
                            split_hidden(master, out, sheet)
                        else:
                            for n in split_independent(master, out, sheet):
                                if n not in r.limitations:
                                    r.limitations.append(n)
                    except SplitNotSafeError as exc:
                        raise SplitNotSafeError([f"'{sheet}': {x}" for x in exc.reasons]) from exc
                    self._preserve(master, out, o.split_mode.value, "preservation_split")
                    staged.append((out, final, sheet))
                r.stages.append("split")

            self._p(92, "Validating outputs")
            for out, final, sheet in staged:
                self.cancel.raise_if_cancelled()
                rec = OutputRecord(str(final), out.stat().st_size, sheet)
                try:
                    self._validate(out, "validate_output", native=o.native_check, ext=ext)
                    rec.validated = True
                except ValidationFailedError as exc:
                    rec.validation_errors = [exc.report.summary()] if exc.report else [str(exc)]
                    r.outputs.append(rec)
                    raise
                r.outputs.append(rec)
            r.stages.append("validate_output")

            self.cancel.raise_if_cancelled()          # last point at which cancelling is possible
            publish([(s, f) for s, f, _ in staged])
            r.stages.append("publish")
            r.output_size = sum(x.size for x in r.outputs)

            r.source_sha256_after = sha256_file(src)
            r.source_unchanged = r.source_sha256_after == r.source_sha256_before
            if not r.source_unchanged:
                raise OptimizerError("Source file changed during processing.", stage="source_integrity")
            r.not_verified.append("Output was not opened in Microsoft Excel by this application.")
            r.status = Status.COMPLETED_WITH_WARNINGS if r.warnings else Status.COMPLETED
            self._p(100, r.status.value)
        except CancelledError as exc:
            r.outputs = []
            self._fail(Status.CANCELLED, exc)
        except ValidationFailedError as exc:
            r.outputs = [x for x in r.outputs]
            self._fail(Status.VALIDATION_FAILED, exc)
        except OptimizerError as exc:
            self._fail(Status.FAILED, exc)
        except PermissionError as exc:
            log.exception("Permission denied")
            r.failed_stage = "permission"
            r.error = f"Permission denied: {exc.filename or ''}".strip()
            r.error_hint = "Close the workbook in Excel, make sure you can write to the output folder, and try again."
            r.status = Status.FAILED
        except OSError as exc:
            log.exception("OS error")
            r.failed_stage = "filesystem"
            r.error = f"File system error: {exc.strerror or exc}"
            r.error_hint = "Check that the drive or network share is connected, has free space, and the path is not too long."
            r.status = Status.FAILED
        except Exception as exc:  # noqa: BLE001
            log.exception("Unexpected failure")
            r.failed_stage = "unexpected"
            r.error = f"{type(exc).__name__}: {exc}"
            r.error_hint = "This is a bug. Use Help > Copy diagnostics and send the log file to PatronHubDevs support."
            r.status = Status.FAILED
        finally:
            if staging:
                staging.cleanup()
            self._write_report()
        return r

    def _fail(self, status: Status, exc: OptimizerError) -> None:
        self.report.status = status
        self.report.failed_stage = exc.stage
        self.report.error = str(exc)
        self.report.error_hint = exc.hint
        if status != Status.CANCELLED:
            log.error("Processing failed at stage %s (%s)", exc.stage, type(exc).__name__)

    def _write_report(self) -> None:
        # Reports contain file names, counts and issue codes, never cell content or passwords.
        if not self.o.write_report or self.report.status == Status.CANCELLED:
            return
        try:
            out_dir = Path(self.o.output_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            p = out_dir / f"{Path(self.o.source).stem}_processing_report_{stamp}.json"
            p.write_text(self.report.to_json(), encoding="utf-8")
            self.report.report_path = str(p)
        except OSError:
            pass
