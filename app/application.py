"""Qt application bootstrap.

Startup order matters on computers other than the developer's:
logging (never fatal) -> runtime checks -> import Qt (friendly message if the runtime
is damaged) -> install exception hooks -> show the window.
"""
import sys
import threading

from app.config import CONFIG
from app.constants import APP_NAME, APP_VERSION, PUBLISHER
from utils.crash_report import format_exception, show_fatal
from utils.env_check import diagnostics, runtime_problems
from utils.logging_config import configure_logging, get_logger


def _install_excepthooks(log) -> None:
    def hook(exc_type, exc, tb):
        text = format_exception(exc_type, exc, tb)
        log.error("Unhandled exception:\n%s", text)
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            if QApplication.instance() is not None and threading.current_thread() is threading.main_thread():
                QMessageBox.critical(None, f"{APP_NAME} - unexpected error",
                                     f"An unexpected error occurred:\n{exc_type.__name__}: {exc}\n\n"
                                     "Details were written to the log file (Help > Open log folder).")
                return
        except Exception:  # noqa: BLE001
            pass
        show_fatal(f"{APP_NAME} - unexpected error", f"{exc_type.__name__}: {exc}")

    sys.excepthook = hook
    threading.excepthook = lambda args: log.error("Thread exception:\n%s", format_exception(args.exc_type, args.exc_value, args.exc_traceback))


def run() -> int:
    log_file = configure_logging(CONFIG.log_file)
    log = get_logger("app")
    try:
        log.info("Starting %s %s by %s | %s", APP_NAME, APP_VERSION, PUBLISHER, diagnostics())
    except Exception:  # noqa: BLE001
        log.exception("Diagnostics unavailable")
    problems = runtime_problems()
    if problems:
        show_fatal(f"{APP_NAME} cannot start", "This computer does not meet the requirements:\n- " + "\n- ".join(problems))
        return 2
    try:
        from PySide6.QtWidgets import QApplication
        from ui.icons import create_app_icon
        from ui.main_window import MainWindow
    except ImportError as exc:
        log.exception("Qt runtime could not be loaded")
        show_fatal(f"{APP_NAME} cannot start",
                   f"The Qt user-interface runtime could not be loaded ({exc}).\n\n"
                   "If you run from source: py -m pip install -r requirements.txt\n"
                   "If you use the packaged app: install the 'Microsoft Visual C++ 2015-2022 Redistributable (x64)' "
                   "and reinstall the application.")
        return 3
    _install_excepthooks(log)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(PUBLISHER)
    app.setWindowIcon(create_app_icon())
    from ui.main_window import build_default_state
    from ui.theme_manager import theme
    theme.attach(app)
    window = MainWindow(build_default_state())
    window.show()
    return app.exec()
