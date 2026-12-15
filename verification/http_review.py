"""Inspect ordinary HTTP responses from a fresh local test server."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.test_api import ApiScenario


def inspect():
    rows = []
    def check(name, passed):
        rows.append({"check":name, "passed":bool(passed)})
    ApiScenario.setUpClass()
    try:
        query = ApiScenario.exchange
        code, catalog, headers = query("GET", "/services")
        check("public catalog returns JSON",code==200 and isinstance(catalog,list) and "application/json" in headers["Content-Type"])
        check("catalog response prevents content sniffing",headers.get("X-Content-Type-Options")=="nosniff")
        code, _, headers = query("GET", "/me")
        check("anonymous profile requires bearer authentication",code==401 and headers.get("WWW-Authenticate")=="Bearer")
        code, data, headers=query("POST","/auth/login",{"login":"chief","password":ApiScenario.password})
        check("token response excludes password and database digest",code==200 and set(data)=={"access_token","token_type","expires"})
        check("token response disables storage",headers.get("Cache-Control")=="no-store")
        token=data["access_token"]
        code, data, headers=query("GET","/me",token=token)
        check("profile exposes only intended fields",code==200 and set(data)=={"id","login","role"})
        check("profile disables storage",headers.get("Cache-Control")=="no-store")
        check("profile sets referrer policy",headers.get("Referrer-Policy")=="no-referrer")
        code, _, _=query("POST","/auth/logout",token=token)
        check("logout succeeds without a response body",code==204)
        code, _, _=query("GET","/me",token=token)
        check("revoked session is rejected",code==401)
    finally:
        ApiScenario.doClassCleanups()
    return rows


if __name__=="__main__":
    result=inspect()
    Path(sys.argv[1]).write_text(json.dumps(result,indent=2), encoding="utf-8")
    print(sum(x["passed"] for x in result),"/",len(result))
    sys.exit(any(not x["passed"] for x in result))
