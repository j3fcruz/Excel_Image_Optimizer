"""Typed data models shared across core modules."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class Severity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


class Status(str, Enum):
    PROCESSING = "Processing"
    COMPLETED = "Completed"
    COMPLETED_WITH_WARNINGS = "Completed with warnings"
    FAILED = "Failed"
    VALIDATION_FAILED = "Validation failed"
    CANCELLED = "Cancelled"


class SplitMode(str, Enum):
    NONE = "none"
    HIDDEN = "hidden"            # all sheets kept; others hidden (NOT independent)
    INDEPENDENT = "independent"  # other sheets physically removed (strict safety checks)


@dataclass
class ValidationIssue:
    severity: Severity
    code: str
    message: str
    part: str = ""


@dataclass
class ValidationReport:
    path: str
    issues: list[ValidationIssue] = field(default_factory=list)
    checks_run: list[str] = field(default_factory=list)
    not_verified: list[str] = field(default_factory=list)

    def add(self, severity: Severity, code: str, message: str, part: str = "") -> None:
        self.issues.append(ValidationIssue(severity, code, message, part))

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == Severity.ERROR]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == Severity.WARNING]

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        return "; ".join(f"[{i.code}] {i.message}" + (f" ({i.part})" if i.part else "") for i in self.errors) or "no errors"


@dataclass
class ImageResult:
    part: str
    original_bytes: int
    new_bytes: int
    changed: bool
    reason: str
    is_problem: bool = False   # True when optimisation failed (not merely "no gain")


@dataclass
class OptimizationSummary:
    images: list[ImageResult] = field(default_factory=list)

    @property
    def optimized(self) -> int:
        return sum(1 for i in self.images if i.changed)

    @property
    def kept(self) -> int:
        return sum(1 for i in self.images if not i.changed)

    @property
    def problems(self) -> list[ImageResult]:
        return [i for i in self.images if i.is_problem]


@dataclass
class ProcessingOptions:
    source: Path
    output_dir: Path
    output_file: Optional[Path] = None
    quality: int = 75
    max_dimension: int = 1920
    optimize_images: bool = True
    split_mode: SplitMode = SplitMode.NONE
    sheets: Optional[list[str]] = None
    allow_overwrite: bool = False
    native_check: bool = False
    output_suffix: str = "_optimized"
    optimize_png: bool = True
    write_report: bool = True


@dataclass
class OutputRecord:
    path: str
    size: int
    sheet: str = ""
    validated: bool = False
    validation_errors: list[str] = field(default_factory=list)


@dataclass
class ProcessingReport:
    source: str
    status: Status = Status.PROCESSING
    failed_stage: str = ""
    error: str = ""
    warnings: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    stages: list[str] = field(default_factory=list)
    outputs: list[OutputRecord] = field(default_factory=list)
    existing_outputs: list[str] = field(default_factory=list)
    sheets_detected: int = 0
    sheets_visible: int = 0
    sheets_hidden: int = 0
    sheets_very_hidden: int = 0
    sheets_selected: int = 0
    images_total: int = 0
    images_optimized: int = 0
    images_kept: int = 0
    image_reasons: dict = field(default_factory=dict)
    largest_kept_images: list = field(default_factory=list)
    source_size: int = 0
    output_size: int = 0
    source_sha256_before: str = ""
    source_sha256_after: str = ""
    source_unchanged: Optional[bool] = None
    not_verified: list[str] = field(default_factory=list)
    report_path: str = ""
    error_hint: str = ""
    conversion_backend: str = ""
    environment: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["status"] = self.status.value
        return d

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    def to_text(self) -> str:
        lines = [f"Status: {self.status.value}"]
        if self.failed_stage:
            lines.append(f"Failing stage: {self.failed_stage}")
        if self.error:
            lines.append(f"Error: {self.error}")
        if self.error_hint:
            lines.append(f"What to do: {self.error_hint}")
        lines.append(f"Stages completed: {', '.join(self.stages) or '-'}")
        lines.append(f"Worksheets: {self.sheets_selected} selected / {self.sheets_detected} detected "
                     f"(visible {self.sheets_visible}, hidden {self.sheets_hidden}, veryHidden {self.sheets_very_hidden})")
        lines.append(f"Images: {self.images_optimized} optimised, {self.images_kept} kept as-is (total {self.images_total})")
        for reason, n in sorted(self.image_reasons.items(), key=lambda kv: -kv[1]):
            lines.append(f"  images {reason}: {n}")
        for item in self.largest_kept_images:
            lines.append(f"  largest kept: {item}")
        lines.append(f"Source size: {self.source_size:,} B; output size: {self.output_size:,} B")
        if self.source_unchanged is not None:
            lines.append(f"Source file unchanged: {'yes' if self.source_unchanged else 'NO'}")
        for o in self.outputs:
            lines.append(f"Output: {o.path} ({o.size:,} B, validated={o.validated})")
        for w in self.warnings:
            lines.append(f"Warning: {w}")
        for w in self.limitations:
            lines.append(f"Limitation: {w}")
        for w in self.not_verified:
            lines.append(f"NOT VERIFIED: {w}")
        return "\n".join(lines)
