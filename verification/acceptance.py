"""Replay the twelve acceptance cards and retain only non-secret evidence."""
import json
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
from decimal import Decimal

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tests.test_api import ApiScenario


def main():
    ApiScenario.setUpClass()
    log, tokens = [], {}
    def request(case, role, method, path, expected, body=None):
        status, data = ApiScenario.call(method,path,body,tokens.get(role))
        assert status == expected, (case, method, path, status, expected)
        if path == "/auth/login" and status == 200:
            tokens[body["login"]] = data["access_token"]
        safe = {k:v for k,v in data.items() if k != "access_token"} if isinstance(data,dict) else data
        log.append(dict(case=case, role=role, method=method,path=path,status=status,response=safe))
        return data
    try:
        def creds(user):
            return {"login":user,"password":ApiScenario.password}
        request(0,None,"POST","/auth/login",200,creds("chief"))
        for user in ["owner","other","worker_a","worker_b"]:
            if user.startswith("worker"):
                profile=request(0,"chief","POST","/staff",201,{**creds(user),"role":"mechanic"})
                if user=="worker_a":
                    worker=profile["id"]
            else:
                request(0,None,"POST","/auth/register",201,creds(user))
            request(0,None,"POST","/auth/login",200,creds(user))
        car=request(0,"owner","POST","/cars",201,{"model":"Corolla","vin":"JTDBR32E720123456"})["id"]
        service=request(0,"chief","POST","/services",201,{"name":"Диагностика","price":"1500.40"})["id"]
        request(1,None,"GET","/services",200)
        request(1,None,"GET","/me",401)
        request(2,None,"POST","/auth/register",422,{**creds("extra"),"role":"admin"})
        request(2,None,"POST","/auth/login",401,creds("extra"))
        request(3,"other","GET",f"/cars/{car}",404)
        slot=(datetime.now(timezone.utc)+timedelta(days=1)).replace(minute=0,second=0,microsecond=0)
        booking={"car_id":car,"service_id":service,"scheduled":slot.isoformat()}
        request(4,"owner","POST","/appointments",422,{**booking,"scheduled":slot.replace(tzinfo=None).isoformat()})
        first=request(4,"owner","POST","/appointments",201,booking)["id"]
        request(5,"owner","POST","/appointments",409,booking)
        request(5,"owner","POST",f"/appointments/{first}/cancel",200)
        second=request(5,"owner","POST","/appointments",201,booking)["id"]
        request(6,"chief","PUT",f"/services/{service}",200,{"name":"Диагностика","price":"3000.00"})
        request(6,"chief","GET","/mechanics",200)
        accept=f"/appointments/{second}/accept"
        order=request(6,"chief","POST",accept,201,{"mechanic_id":worker})["id"]
        request(6,"chief","POST",accept,409,{"mechanic_id":worker})
        snapshot=request(6,"owner","GET",f"/appointments/{second}",200)
        assert Decimal(str(snapshot["quoted_price"])) == Decimal("1500.40")
        url=f"/orders/{order}"
        request(7,"worker_b","POST",url+"/start",404)
        request(7,"worker_a","GET","/orders",200)
        request(8,"worker_a","POST",url+"/start",200)
        request(8,"worker_a","POST",url+"/finish",409)
        request(9,"worker_a","PUT",url+"/diagnosis",200,{"text":"Замена крепежа"})
        part=request(9,"worker_a","POST",url+"/parts",201,{"name":"Крепёж","quantity":2,"unit_price":"104.95"})
        finish=request(9,"worker_a","POST",url+"/finish",200)
        history=request(9,"owner","GET",f"/cars/{car}/history",200)
        request(10,"worker_a","DELETE",url+f"/parts/{part['id']}",409)
        card=request(10,"owner","GET",url,200)
        request(11,"owner","GET","/reports/completed",403)
        summary=request(11,"chief","GET","/reports/completed",200)
        assert summary["count"]==1 and finish["status"]=="completed"
        assert all(Decimal(str(x["total"]))==Decimal("1710.30") for x in [finish,history[0],card,summary])
        request(12,"owner","POST","/auth/logout",204)
        request(12,"owner","GET","/me",401)
        Path(sys.argv[1]).write_text(json.dumps({"completed_utc":datetime.now(timezone.utc).isoformat(),
            "requests":log},indent=2,ensure_ascii=False),encoding="utf-8")
        print("12 scenarios passed;",sum(r["case"]>0 for r in log),"HTTP checks")
    finally:
        ApiScenario.doClassCleanups()


if __name__=="__main__":
    main()
