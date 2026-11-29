"""Assemble a small Gradio Space upload from the workbench and its built UI."""

import argparse
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def pack(destination: Path) -> None:
    templates = Path(__file__).resolve().parent
    project = templates.parents[1]
    dist = project / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        raise FileNotFoundError("Build the frontend first with npm run build in frontend/.")

    destination.mkdir(parents=True, exist_ok=True)
    for name in ("app.py", "README.md", "requirements.txt"):
        shutil.copyfile(templates / name, destination / name)

    with ZipFile(destination / "forgeai.zip", "w", compression=ZIP_DEFLATED) as bundle:
        for folder in (project / "forge", project / "demos", dist):
            for path in sorted(folder.rglob("*")):
                relative = path.relative_to(project)
                if (path.is_file() and path.suffix != ".pyc" and "__pycache__" not in relative.parts
                        and not any(part.startswith(".") for part in relative.parts)):
                    bundle.write(path, relative.as_posix())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    pack(parser.parse_args().destination)
