"""Assemble a small Gradio Space upload from the workbench and its built UI."""

import argparse
import io
import os
import shutil
from base64 import urlsafe_b64decode
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile


def pack(destination: Path, *, key_file: Path | None = None) -> None:
    templates = Path(__file__).resolve().parent
    project = templates.parents[1]
    dist = project / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        raise FileNotFoundError("Build the frontend first with npm run build in frontend/.")

    destination.mkdir(parents=True, exist_ok=True)
    for name in ("README.md", "requirements.txt"):
        shutil.copyfile(templates / name, destination / name)

    bundle_path = destination / "forgeai.zip"
    if key_file is not None and bundle_path.exists():
        raise ValueError("Use a separate destination for the encrypted reviewer bundle.")
    archive = io.BytesIO() if key_file is not None else bundle_path
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as bundle:
        for folder in (project / "forge", project / "demos", dist):
            for path in sorted(folder.rglob("*")):
                relative = path.relative_to(project)
                if (path.is_file() and path.suffix != ".pyc" and "__pycache__" not in relative.parts
                        and not any(part.startswith(".") for part in relative.parts)):
                    bundle.write(path, relative.as_posix())

    if key_file is None:
        shutil.copyfile(templates / "app.py", destination / "app.py")
        return

    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    launcher = templates / "launch_encrypted.py"
    shutil.copyfile(launcher, destination / "app.py")
    runtime = io.BytesIO()
    with ZipFile(runtime, "w", compression=ZIP_STORED) as package:
        package.write(templates / "app.py", "app.py")
        package.writestr("forgeai.zip", archive.getvalue())
    nonce = os.urandom(12)
    key = urlsafe_b64decode(key_file.read_text().strip() + "=")
    encrypted = AESGCM(key).encrypt(nonce, runtime.getvalue(), b"forgeai-review-v1")
    (destination / "forgeai.enc").write_bytes(nonce + encrypted)
    with (destination / "requirements.txt").open("a") as requirements:
        requirements.write("cryptography>=44,<50\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--key-file", type=Path, help="Encrypt the reviewer deployment with a URL-safe base64 key")
    args = parser.parse_args()
    pack(args.destination, key_file=args.key_file)
