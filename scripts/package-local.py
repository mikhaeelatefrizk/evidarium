"""Package a clean checkout after pnpm install --frozen-lockfile and pnpm build:local."""
import hashlib
import io
import json
import re
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "release-output"
SOURCE, LOCAL = "evidarium-source.zip", "evidarium-local.zip"
SKIP = {
    ".git", ".venv", ".sites-runtime", ".agents", ".codex", ".wrangler", ".next",
    ".vinext", ".ci-deps", ".vercel", ".ssh", ".gnupg", "__pycache__", "node_modules",
    "dist", "dist-local", "downloads", "release-output", "outputs", "work", "coverage",
    "upload", "identity.json", "server.lock", "next-env.d.ts", "live-verification.json",
}
PRIVATE = re.compile(r"\.(?:pyc|pem|key|p12|pfx|gguf|sqlite3?|db|log|tsbuildinfo)$", re.I)

# Runtime files only. The UI already bundles its dependencies. Never walk node_modules.
RUNTIME = {
    "jstat": ("1.9.6", ["dist/jstat.js"]),
    "saxes": ("6.0.0", ["saxes.js"]),
    "xmlchars": ("2.2.0", ["xmlchars.js", "xml/1.0/ed4.js", "xml/1.0/ed5.js",
                          "xml/1.1/ed2.js", "xmlns/1.0/ed3.js"]),
    "unpdf": ("1.8.1", ["dist/index.mjs", "dist/index.cjs", "dist/pdfjs.mjs"]),
}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def git(*args, data=None):
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], cwd=ROOT, input=data
    )


def clean_commit():
    require(Path(git("rev-parse", "--show-toplevel").decode().strip()).resolve() == ROOT,
            "Run in the Evidarium repository.")
    require(not git("status", "--porcelain=v1", "--untracked-files=all", "--",
                    ".", ":(exclude)release-output"), "Packaging requires a clean Git checkout.")
    return git("rev-parse", "--verify", "HEAD^{commit}").decode().strip()


def source_files(commit):
    """Read exact committed blobs, bypassing worktree filters and export-subst."""
    entries = []
    for item in git("ls-tree", "-rz", "--full-tree", commit).split(b"\0"):
        if not item:
            continue
        meta, raw = item.split(b"\t", 1)
        mode, kind, oid = meta.split()
        require(kind == b"blob" and mode in (b"100644", b"100755"),
                "Symlinks and submodules are not release inputs.")
        name = raw.decode("utf-8")
        parts = name.lower().split("/")
        if (SKIP.intersection(parts) or PRIVATE.search(name)
                or any(p.startswith(".env") for p in parts)):
            continue
        if any(p.startswith(".") for p in parts):
            if name not in (".gitignore", ".openai/hosting.json") and not name.startswith((".github/workflows/", ".github/actions/")):
                continue
        entries.append((name, mode == b"100755", oid))

    blobs = io.BytesIO(git("cat-file", "--batch", data=b"".join(oid+b"\n" for _, _, oid in entries)))
    files = {}
    for name, executable, oid in entries:
        received, kind, size = blobs.readline().split()
        content = blobs.read(int(size))
        require(received == oid and kind == b"blob" and len(content) == int(size)
                and blobs.read(1) == b"\n", "Incomplete Git object stream.")
        files[name] = (content, executable)
    return files


def read_file(root, relative):
    """No symbolic links within the approved package or build directory."""
    path = root / relative
    require(path.resolve(strict=True) == path and path.is_file(), "Expected a regular release file.")
    content = path.read_bytes()
    require(content, f"Empty release input: {relative}")
    return content


def built_files(source):
    root = ROOT / "dist-local"
    require(root.is_dir() and not root.is_symlink(), "Build the local UI before packaging.")
    index = read_file(root, "index.html")
    assets = set(re.findall(r'(?:src|href)="/(assets/[^"]+)"', index.decode("utf-8")))
    require({Path(asset).suffix for asset in assets} == {".css", ".js"}
            and all(re.fullmatch(r"assets/[\w-]+-[\w-]{8,}\.(?:css|js)", a) for a in assets),
            "Expected hashed JS and CSS assets from the local Vite build.")
    expected = {"index.html": index}
    for asset in assets:
        expected[asset] = read_file(root, asset)
    for name in ("favicon.svg", "guide.html", "guide-ar.html", "examples/bcg-effects.csv"):
        original = source["public/" + name][0]
        require(read_file(root, name) == original, f"Stale or changed local asset: {name}")
        expected[name] = original
    for path in root.rglob("*"):
        require(not path.is_symlink() and
                (path.is_dir() or path.relative_to(root).as_posix() in expected),
                "Unexpected file or link in dist-local. Build from a clean checkout.")
    return {"dist-local/" + name: (data, False) for name, data in expected.items()}


def runtime_files(source, package):
    modules = ROOT / "node_modules"
    lock = source["pnpm-lock.yaml"][0].decode("utf-8")
    files = {}
    for name, (version, paths) in RUNTIME.items():
        pin = f"{name}@{version}"
        require(f"\n  {pin}:\n    resolution: {{integrity: sha512-" in lock,
                f"Missing integrity pin for {pin}")
        if name == "xmlchars":
            # pnpm exposes this transitive dependency alongside saxes, not at the root.
            link = (modules / "saxes").resolve(strict=True).parent / name
            require("\n  saxes@6.0.0:\n    dependencies:\n      xmlchars: 2.2.0\n" in lock,
                    "Review the saxes runtime dependency graph.")
        else:
            require(package["dependencies"].get(name) == version, f"Unpinned dependency: {name}")
            link = modules / name
        # Resolve the package directory, not an entry point. unpdf's public entry
        # is under dist/ and its exports do not expose package.json.
        root = modules / ".pnpm" / pin / "node_modules" / name
        require(link.resolve(strict=True) == root, f"Expected a frozen pnpm install of {pin}")
        manifest = read_file(root, "package.json")
        info = json.loads(manifest)
        require(info["name"] == name and info["version"] == version, f"Package mismatch: {pin}")
        expected_deps = {"xmlchars"} if name == "saxes" else set()
        require(set(info.get("dependencies", {})) == expected_deps, f"Review runtime files for {pin}")
        prefix = "node_modules/" + name + "/"
        files[prefix + "package.json"] = (manifest, False)
        # saxes 6 omits LICENSE from its npm tarball. Use the committed ISC text.
        license_text = source["vendor/saxes.LICENSE"][0] if name == "saxes" else read_file(root, "LICENSE")
        require(b"Copyright" in license_text and b"Permission" in license_text, f"Missing license for {pin}")
        files[prefix + "LICENSE"] = (license_text, False)
        for path in paths:
            files[prefix + path] = (read_file(root, path), False)
    return files


def archive(target, metadata, *groups):
    entries = sorted((name, data, executable) for group in groups
                     for name, (data, executable) in group.items())
    seen = set()
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as output:
        output.comment = json.dumps(metadata, sort_keys=True).encode()
        for name, data, executable in entries:
            require(re.fullmatch(r"[\w./@\[\]()-]+", name, re.ASCII)
                    and not {"", ".", ".."}.intersection(name.split("/"))
                    and name.casefold() not in seen, "Unsafe or duplicate ZIP path.")
            seen.add(name.casefold())
            info = zipfile.ZipInfo("evidarium/" + name)  # Fixed ZIP epoch for all files.
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | (0o755 if executable else 0o644)) << 16
            output.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(target) as bundle:
        require(bundle.testzip() is None, "ZIP integrity check failed.")
    return {"file": target.name, "bytes": target.stat().st_size,
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}


def main():
    commit = clean_commit()
    source = source_files(commit)
    package = json.loads(source["package.json"][0])
    require(package["name"] == "evidarium" and re.fullmatch(r"\d+\.\d+\.\d+", package["version"]),
            "Expected the Evidarium release package.")
    require(json.loads(source[".openai/hosting.json"][0]) == {"d1": "DB", "r2": "BUCKET"},
            "Only generic local bindings may be released.")
    for required in ("LICENSE", "THIRD_PARTY_NOTICES.md", "vendor/pdfjs.LICENSE", "start.sh",
                     "start-windows.ps1", "companion/server.mjs", "companion/requirements.txt"):
        require(required in source and source[required][0], f"Missing release input: {required}")
    built = built_files(source)
    runtime = runtime_files(source, package)
    metadata = {"version": package["version"], "commit": commit}
    require(not OUTPUT.is_symlink(), "Invalid release directory.")
    OUTPUT.mkdir(exist_ok=True)
    for path in OUTPUT.iterdir():
        require(path.name in (SOURCE, LOCAL, "checksums.json") and path.is_file() and not path.is_symlink(),
                "Unexpected release-output contents.")
    with tempfile.TemporaryDirectory(dir=OUTPUT) as temp:
        stage = Path(temp)
        files = [archive(stage / SOURCE, metadata, source),
                 archive(stage / LOCAL, metadata, source, built, runtime)]
        result = json.dumps({**metadata, "artifacts": files}, indent=2) + "\n"
        (stage / "checksums.json").write_text(result, encoding="utf-8")
        require(clean_commit() == commit, "Checkout changed during packaging.")
        for name in (SOURCE, LOCAL, "checksums.json"):
            (stage / name).replace(OUTPUT / name)
    print(result, end="")


if __name__ == "__main__":
    main()
