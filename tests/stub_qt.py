"""A permissive fake of PySide6, used ONLY to execute our own UI logic where Qt is unavailable.

It catches NameError/AttributeError/flow bugs in our code. It does NOT verify Qt API usage,
layout or appearance - those need the real GUI smoke test (tests/test_gui_smoke.py).
"""
import sys
import types


class _Meta(type):
    def __getattr__(cls, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return Any()


class Any(metaclass=_Meta):
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return Any()

    def __call__(self, *a, **k):
        return Any()

    def __iter__(self):
        return iter(())

    def __bool__(self):
        return True

    def __add__(self, other):
        return Any()

    __sub__ = __rsub__ = __radd__ = __mul__ = __rmul__ = __truediv__ = __floordiv__ = __add__

    def __lt__(self, other):
        return False

    __gt__ = __le__ = __ge__ = __lt__

    def __and__(self, other):
        return 0

    __rand__ = __and__

    def __or__(self, other):
        return Any()

    __ror__ = __or__

    def __index__(self):
        return 0

    def __eq__(self, other):
        return other == 0

    __hash__ = object.__hash__

    def __invert__(self):
        return Any()


class _Bound:
    def __init__(self):
        self.slots = []

    def connect(self, fn, *a, **k):
        self.slots.append(fn)

    def disconnect(self, *a):
        self.slots.clear()

    def emit(self, *args):
        for fn in list(self.slots):
            fn(*args)


class Signal:
    """Working signal: connected callables really run (synchronously)."""

    def __init__(self, *types):
        self.name = None

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, objtype=None):
        if obj is None:
            return self
        return obj.__dict__.setdefault("_sig_" + self.name, _Bound())


class QObject:
    def __init__(self, *a, **k):
        pass

    def moveToThread(self, thread):
        pass

    def deleteLater(self):
        pass


class QThread(QObject):
    started = Signal()

    def start(self):                       # runs the worker synchronously: deterministic tests
        self.started.emit()

    def quit(self):
        pass

    def wait(self, *a):
        return True


def _module(name):
    mod = types.ModuleType(name)

    def getattr_(attr):
        if attr.startswith("__"):
            raise AttributeError(attr)
        if attr == "Slot":
            return lambda *a, **k: (lambda fn: fn)
        cls = type(attr, (Any,), {})
        setattr(mod, attr, cls)
        return cls
    mod.__getattr__ = getattr_
    return mod


def install() -> None:
    for name in ("PySide6", "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets"):
        sys.modules[name] = _module(name)
    core = sys.modules["PySide6.QtCore"]
    core.Signal, core.QObject, core.QThread = Signal, QObject, QThread
    core.Slot = lambda *a, **k: (lambda fn: fn)
    for extra in ("PySide6.QtSvg",):
        sys.modules[extra] = _module(extra)
    sys.modules["PySide6"].QtCore = sys.modules["PySide6.QtCore"]
    sys.modules["PySide6"].QtGui = sys.modules["PySide6.QtGui"]
    sys.modules["PySide6"].QtWidgets = sys.modules["PySide6.QtWidgets"]


def uninstall() -> None:
    for name in [n for n in sys.modules if n.startswith("PySide6")]:
        del sys.modules[name]
    for name in [n for n in sys.modules if n.startswith("ui.") or n == "ui"]:
        if name != "ui":
            del sys.modules[name]
