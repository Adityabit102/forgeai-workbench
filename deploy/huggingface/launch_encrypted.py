"""Load the reviewer runtime using the key stored in the Space's secrets."""

import io
import os
import runpy
import tempfile
from base64 import urlsafe_b64decode
from pathlib import Path
from zipfile import ZipFile

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


if __name__ == "__main__":
    key = urlsafe_b64decode(os.environ["FORGE_DEPLOY_KEY"] + "=")
    payload = Path(__file__).with_name("forgeai.enc").read_bytes()
    runtime = AESGCM(key).decrypt(payload[:12], payload[12:], b"forgeai-review-v1")
    with tempfile.TemporaryDirectory(prefix="forgeai-reviewer-") as directory:
        root = Path(directory)
        with ZipFile(io.BytesIO(runtime)) as package:
            for name in ("app.py", "forgeai.zip"):
                (root / name).write_bytes(package.read(name))
        runpy.run_path(str(root / "app.py"), run_name="__main__")
