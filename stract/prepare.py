"""Prepare the pinned Stract source tree for a bounded local index."""
import hashlib
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent
base = Path("upstream")
digest = hashlib.sha256((base / "Cargo.lock").read_bytes()).hexdigest()
if digest != "ce567a4caffab48725f9cd517cde7db04526f7b3515ecdfd68b9102b1756993a":
    raise ValueError("Unexpected dependency lock")
source = base / "crates/core/src"
writer = source / "inverted_index/indexing.rs"
text = writer.read_text()
before = "writer_with_num_threads(1, 1_000_000_000)"
if text.count(before) != 1:
    raise ValueError("Unexpected Stract writer")
# Modified in December 2026. The index only handles up to 50 short records.
writer.write_text(text.replace(before, "writer_with_num_threads(1, 48_000_000)"))
(source / "bin").mkdir()
shutil.copyfile(ROOT / "research.rs", source / "bin/research.rs")
# The upstream lock includes a Swagger dependency, even for this offline CLI.
# Omit all web assets and its GitHub download during the build.
with zipfile.ZipFile("offline.zip", "w") as out:
    out.writestr("empty/dist/swagger-initializer.js", "")
