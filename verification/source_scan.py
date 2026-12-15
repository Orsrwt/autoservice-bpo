"""Targeted, reproducible static checks for this application's Python sources."""
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = {("post", "/auth/login"), ("post", "/auth/register"), ("get", "/services"), ("get", "/services/{service_id}")}
METHODS = {"get", "post", "put", "patch", "delete"}
WATCH = {"eval", "exec", "os.system", "pickle.loads", "pickle.load", "marshal.loads", "yaml.unsafe_load"}


def scan():
    paths = sorted((ROOT / "garage").rglob("*.py")) + [ROOT / "manage.py"]
    findings, routes = [], []
    for path in paths:
        rel = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=rel)
        def flag(rule, node):
            findings.append({"rule": rule, "file": rel, "line": node.lineno})
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = ast.unparse(node.func)
                if fn in WATCH:
                    flag("dynamic_or_unsafe_call", node)
                if fn.endswith((".raw", ".extra", ".cursor", ".RawSQL")):
                    flag("manual_sql_review", node)
                if fn.startswith("subprocess.") and any(k.arg=="shell" and isinstance(k.value,ast.Constant)
                                                          and k.value.value is True for k in node.keywords):
                    flag("shell_enabled", node)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    if not (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                            and ast.unparse(d.func.value)=="app" and d.func.attr in METHODS):
                        continue
                    method, route = d.func.attr, ast.literal_eval(d.args[0])
                    guards = [ast.unparse(x.args[0]) for x in node.args.defaults if isinstance(x, ast.Call)
                              and ast.unparse(x.func)=="Depends" and x.args]
                    routes.append({"method":method.upper(), "path":route, "dependencies":guards})
                    if (method,route) not in PUBLIC and not set(guards).intersection({"admin","client","mechanic","account","session"}):
                        flag("route_missing_expected_guard",node)
    return {"scope":"garage/**/*.py and manage.py", "engine":"Python ast; project-specific rules",
            "files":len(paths),"route_count":len(routes),"expected_public_routes":len(PUBLIC),
            "rules":["dynamic_or_unsafe_call","manual_sql_review","shell_enabled","route_missing_expected_guard"],
            "findings":findings,"routes":routes}


if __name__ == "__main__":
    result=scan()
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(result["files"],"files;",result["route_count"],"routes;",len(result["findings"]),"findings")
    sys.exit(bool(result["findings"]))
