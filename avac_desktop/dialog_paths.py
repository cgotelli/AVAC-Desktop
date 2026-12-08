"""Choose data directories independently of the process working directory."""
from pathlib import Path

from PySide6.QtCore import QStandardPaths

from . import preferences
from .core.workspace import is_protected_directory


def _key(session, purpose):
    # Export choices belong to this project, not to whichever case was used last.
    return f"directories/{purpose}/{session.project_id}" if purpose == "export" else f"directories/{purpose}"


def project_directory(session):
    if session.project_path:
        folder = session.project_path.parent
        return folder.parent if folder.suffix == ".files" else folder
    return session.workspace


def dialog_directory(session, purpose="import"):
    saved = preferences.settings().value(_key(session, purpose), "", type=str)
    remembered = Path(saved) if saved and Path(saved).is_absolute() else None
    project = project_directory(session)
    data = session.terrain.source.parent if session.terrain else None
    documents = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
    if purpose == "project":
        candidates = (project, data, remembered)
    else:
        candidates = (remembered, project, data)
    for folder in (*candidates, Path(documents) if documents else None, Path.home()):
        if folder and folder.is_dir() and not is_protected_directory(folder):
            return folder.resolve()
    raise ValueError("No user data folder is available. Choose a writable folder outside the application installation.")


def remember_directory(session, purpose, filename):
    folder = Path(filename).expanduser().resolve().parent
    if not is_protected_directory(folder):
        store = preferences.settings()
        store.setValue(_key(session, purpose), str(folder))
        store.sync()


def suggested_file(session, filename, purpose="export"):
    path = Path(filename)
    # Explicit destinations (e.g. the user's original release export) retain
    # their location, but never direct a dialog into the program or runtimes.
    if path.is_absolute() and path.parent.is_dir() and not is_protected_directory(path.parent):
        return path
    return dialog_directory(session, purpose)/path.name
