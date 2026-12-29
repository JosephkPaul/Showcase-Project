"""Keeps the files of small open models, so later runs do not depend on the internet."""

import shutil
from pathlib import Path


def keep_model(kind: type, model: str, folder: str) -> str:
    """Downloads an open model once and returns the folder with its files.

    `kind` is the fastembed class that can load it.
    """
    copy = Path(folder) / model.replace("/", "--")
    if not (copy / "complete").exists():
        copy_files(Path(kind(model).model._model_dir), copy)
        (copy / "complete").touch()
    return str(copy)


def copy_files(source: Path, target: Path):
    # Contents only, because storage in the cloud knows no links and no file permissions.
    for file in source.rglob("*"):
        if file.is_file():
            place = target / file.relative_to(source)
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, place)
