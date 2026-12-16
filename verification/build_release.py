"""Build a distributable copy with renamed local variables in two modules."""
import argparse
import ast
import hashlib
import json
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PROTECTED = {"garage/api.py", "garage/domain.py"}


def transform(source):
    tree = ast.parse(source)
    stats = {}
    for fn in tree.body:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda))
               for stmt in fn.body for n in ast.walk(stmt)):
            continue
        body_nodes = [n for stmt in fn.body for n in ast.walk(stmt)]
        parameters = {a.arg for a in ast.walk(fn.args) if isinstance(a, ast.arg)}
        local_names = sorted({n.id for n in body_nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} - parameters)
        occupied = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)} | parameters
        names = {}
        for i, original in enumerate(local_names):
            candidate = f"_v{i:x}"
            while candidate in occupied:
                candidate += "_"
            names[original] = candidate
            occupied.add(candidate)
        for node in body_nodes:
            if isinstance(node, ast.Name) and node.id in names:
                node.id = names[node.id]
        if names:
            stats[fn.name] = len(names)
    transformed = ast.unparse(tree) + "\n"
    compile(transformed, "<release>", "exec")
    return transformed.encode("utf-8"), stats


def build(archive, manifest):
    result = {}
    with tempfile.TemporaryDirectory(dir=archive.parent) as tmp:
        staging = Path(tmp) / "release.zip"
        with ZipFile(staging, "w", ZIP_DEFLATED) as out:
            paths = [ROOT / fn for fn in ("manage.py", "requirements.txt", "requirements-postgres.txt")]
            paths.extend(sorted((ROOT / "garage").rglob("*.py")))
            for path in paths:
                name = path.relative_to(ROOT).as_posix()
                raw = path.read_bytes()
                if name in PROTECTED:
                    payload, stats = transform(raw.decode("utf-8-sig"))
                    result[name] = {"functions_changed": len(stats), "local_names_changed": sum(stats.values()),
                                    "source_sha256": hashlib.sha256(raw).hexdigest(),
                                    "release_sha256": hashlib.sha256(payload).hexdigest()}
                else:
                    payload = raw
                out.writestr(name, payload)
        staging.replace(archive)
    manifest.write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    build(args.archive, args.manifest)
