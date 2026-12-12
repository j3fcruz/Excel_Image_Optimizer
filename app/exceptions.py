"""Dedicated exception hierarchy. Every exception carries the failing stage."""


class OptimizerError(Exception):
    stage = "unknown"

    hint = ""   # user-facing recovery instruction

    def __init__(self, message: str, *, stage: str | None = None, hint: str | None = None):
        super().__init__(message)
        if stage:
            self.stage = stage
        if hint:
            self.hint = hint


class InputValidationError(OptimizerError):
    stage = "validate_input"


class PackageIntegrityError(OptimizerError):
    stage = "package_integrity"


class ConversionError(OptimizerError):
    stage = "convert"


class ImageOptimizationError(OptimizerError):
    stage = "optimize"


class SplitError(OptimizerError):
    stage = "split"


class SplitNotSafeError(SplitError):
    """Raised when a physically independent split cannot be done safely."""

    def __init__(self, reasons: list[str]):
        super().__init__("Independent split is not safe: " + "; ".join(reasons))
        self.reasons = reasons


class OutputExistsError(OptimizerError):
    stage = "output_planning"

    def __init__(self, paths):
        super().__init__("Output file(s) already exist and overwrite was not approved.")
        self.paths = [str(p) for p in paths]


class ValidationFailedError(OptimizerError):
    stage = "validate_output"

    def __init__(self, message: str, report=None, *, stage: str | None = None):
        super().__init__(message, stage=stage)
        self.report = report


class EncryptedWorkbookError(InputValidationError):
    hint = "Open the workbook in Excel, remove the password (File > Info > Protect Workbook), save a copy, and process the copy."


class UnsupportedWorkbookError(InputValidationError):
    pass


class PreflightError(OptimizerError):
    stage = "preflight"


class InsufficientDiskSpaceError(PreflightError):
    hint = "Free up disk space or choose an output folder on a drive with more space."


class OutputNotWritableError(PreflightError):
    hint = "Choose an output folder you can write to, for example a folder inside Documents. Avoid Program Files, read-only drives and protected folders."


class PathTooLongError(PreflightError):
    hint = "Choose a shorter output folder path (for example C:\\Exports) or shorten the workbook file name."


class CancelledError(OptimizerError):
    stage = "cancelled"
