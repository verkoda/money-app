"""Opt-in Web Push transport and RESERVE rules. No ledger writes or cached pages."""
import base64, datetime as dt, json, os, re, time
from pathlib import Path
from urllib.parse import urlsplit
from contextlib import closing
from zoneinfo import ZoneInfo
from core import check, connect, read

CENTRAL = ZoneInfo("America/Chicago")
DEFAULTS = dict(auto=True, debt=True, details=False, hour=7, day=1)
MAX_DEVICES = 8


def init_notifications(db):
    db.execute("create table if not exists push_devices(id text primary key, endpoint text unique not null, subscription text not null, prefs text not null, last_result text, last_test integer not null default 0)")
    db.execute("create table if not exists push_delivery(device text not null, event text not null, created integer not null, result text not null, primary key(device,event))")


def settings(body):
    check(type(body) is dict and set(body) == set(DEFAULTS), "Invalid reminder settings")
    check(all(type(body[k]) is bool for k in ("auto","debt","details")), "Invalid reminder switch")
    check(type(body["hour"]) is int and 5 <= body["hour"] <= 11, "Choose a morning hour")
    check(type(body["day"]) is int and 1 <= body["day"] <= 28, "Choose a review day (1–28)")
    return body


def device_id(value):
    check(type(value) is str and re.fullmatch(r"[a-f0-9-]{36}", value) is not None, "Invalid device identifier")
    return value


def decode_key(s, n):
    check(type(s) is str and len(s) <= 128 and re.fullmatch(r"[A-Za-z0-9_-]+", s) is not None, "Invalid subscription key")
    raw = base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
    check(len(raw) == n, "Invalid subscription key length")
    return raw


def subscription(value):
    check(type(value) is dict, "Invalid subscription")
    endpoint = value.get("endpoint")
    check(type(endpoint) is str and 1 <= len(endpoint) <= 2048 and all(33 <= ord(c) <= 126 for c in endpoint), "Invalid push endpoint")
    u = urlsplit(endpoint)
    # iOS-first, narrowly allow APNs push hosts only. Never follow redirects.
    check(u.scheme == "https" and u.hostname and u.hostname.endswith(".push.apple.com")
          and u.netloc == u.hostname and not u.fragment and u.path.startswith("/") and len(u.path)>1, "Unsupported push provider")
    keys = value.get("keys")
    check(type(keys) is dict, "Invalid subscription keys")
    public = decode_key(keys.get("p256dh"),65)
    from cryptography.hazmat.primitives.asymmetric import ec
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public)
    decode_key(keys.get("auth"),16)
    return dict(endpoint=endpoint, keys={k: keys[k] for k in ("p256dh","auth")})


def transport_config():
    # Provision outside the repository; explicit opt-in at service configuration.
    path = os.environ.get("RESERVE_PUSH_KEY")
    subject = os.environ.get("RESERVE_PUSH_SUBJECT", "")
    if not path or not re.fullmatch(r"mailto:[^@\s]+@[^@\s]+|https://[^\s]+",subject):
        return None
    try:
        from pywebpush import webpush
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        key = serialization.load_pem_private_key(Path(path).read_bytes(),password=None)
        if not isinstance(key,ec.EllipticCurvePrivateKey) or not isinstance(key.curve,ec.SECP256R1):
            return None
        pub = key.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
        return dict(path=path,subject=subject,public=base64.urlsafe_b64encode(pub).decode().rstrip("="))
    except (ImportError,OSError,ValueError,TypeError):
        return None


def public_status(db):
    conf = transport_config()
    return dict(available=bool(conf), publicKey=conf["public"] if conf else None,
                defaults=DEFAULTS, devices=[dict(id=i,prefs=json.loads(p),lastResult=r)
                for i,p,r in db.execute("select id,prefs,last_result from push_devices")])


def send_push(sub, payload, conf, ttl):
    import requests
    from pywebpush import webpush, WebPushException

    class NoRedirect(requests.Session):
        def post(self, url, **kw):
            kw["allow_redirects"] = False
            return super().post(url, **kw)

    # Validate persisted endpoints again, including after restoring a backup.
    try:
        sub = subscription(sub)
        with NoRedirect() as session:
            session.trust_env = False
            r = webpush(subscription_info=sub, data=json.dumps(payload,ensure_ascii=True),
                        vapid_private_key=conf["path"], vapid_claims={"sub":conf["subject"]},
                        ttl=ttl, timeout=8, requests_session=session)
        code = r.status_code
    except WebPushException as e:
        code = e.response.status_code if e.response is not None else 0
    except Exception:
        return "failed"
    if code in (404,410):
        return "expired"
    return "accepted" if 200 <= code < 300 else "failed"


def payload(title, body, tag):
    return dict(title=title,body=body,tag=tag)


def due_autodrafts(ledger, date):
    m = date.month-1
    out=[]
    for r in ledger["years"].get(str(date.year),{}).get("rows",[]):
        if r["kind"]!="bill" or r["method"]!="auto" or not r["include"] or r["annualMonth"] not in (None,m):
            continue
        c=r["months"][m]
        if (c["date"] or r["day"])==date.day and c["status"]!="cleared" and c["amount"]!=0:
            out.append((r["name"],c["amount"]))
    return out


def due_events(ledger, now, prefs):
    # Local wall-clock rules; four-hour catch-up window avoids stale late reminders.
    now=now.astimezone(CENTRAL)
    date=now.date()
    stamp=date.isoformat()
    if prefs["auto"] and prefs["hour"] <= now.hour < prefs["hour"]+4:
        bills=due_autodrafts(ledger,date)
        if bills:
            n=len(bills)
            body=f"{n} automatic payment"+("s are" if n!=1 else " is")+" scheduled today. Verify funds and clearance."
            if prefs["details"]:
                items=[name[:72]+(" · "+f"\${amount/100:,.2f}" if amount is not None else " · amount unknown") for name,amount in bills[:5]]
                body="; ".join(items)+ (f"; +{n-5} more" if n>5 else "")+". Verify funds and clearance."
            yield "auto:"+stamp,payload("Autodrafts scheduled today",body,"auto-"+stamp)
    if prefs["debt"] and date.day==prefs["day"] and 9<=now.hour<13:
        yield "debt:"+stamp[:7],payload("Monthly debt review","Verify your recorded balances and refresh your debt resolution projections.","debt-"+stamp[:7])


def deliver(db, ident, sub, event, message, conf, sender=send_push, ttl=3600, now=None):
    # Claim before the network request. A crash or ambiguous failure is never retried
    # automatically, preventing duplicate interruptions; status remains inspectable.
    now=int(time.time()) if now is None else now
    with db:
        db.execute("begin immediate")
        if not db.execute("select 1 from push_devices where id=? and endpoint=?",(ident,sub["endpoint"])).fetchone():
            return "disabled"
        if not db.execute("insert or ignore into push_delivery values(?,?,?,?)",(ident,event,now,"claimed")).rowcount:
            return "duplicate"
    try:
        result=sender(sub,message,conf,ttl)
    except Exception:
        result="failed"
    if result not in ("accepted","expired","failed"):
        result="failed"
    with db:
        db.execute("begin immediate")
        db.execute("update push_delivery set result=? where device=? and event=?",(result,ident,event))
        db.execute("update push_devices set last_result=? where id=? and endpoint=?",(result,ident,sub["endpoint"]))
        if result=="expired":
            db.execute("delete from push_devices where id=? and endpoint=?",(ident,sub["endpoint"]))
    return result


def tick(db, now, conf, sender=send_push):
    if not conf:
        return
    _,ledger=read(db)
    rows=db.execute("select id,subscription,prefs from push_devices").fetchall()
    for ident,raw,p in rows:
        sub=json.loads(raw)
        for event,message in due_events(ledger,now,settings(json.loads(p))):
            deliver(db,ident,sub,event,message,conf,sender,now=int(now.timestamp()))
    db.execute("delete from push_delivery where created < ?",(int(now.timestamp())-90*86400,))


def change(db, body):
    action=body.get("action")
    ident=device_id(body.get("id"))
    if action=="disable":
        db.execute("delete from push_devices where id=?",(ident,))
        return public_status(db)
    conf=transport_config()
    check(conf is not None,"Push transport not configured on Core")
    if action=="enable":
        sub=subscription(body.get("subscription"))
        prefs=settings(body.get("prefs"))
        with db:
            db.execute("begin immediate")
            existing=db.execute("select id from push_devices where endpoint=?",(sub["endpoint"],)).fetchone()
            if existing and existing[0]!=ident:
                db.execute("delete from push_devices where id=?",(existing[0],))
                # Preserve today's delivery receipts if local browser identity changed.
                db.execute("insert or ignore into push_delivery select ?,event,created,result from push_delivery where device=?",(ident,existing[0]))
            check(db.execute("select 1 from push_devices where id=?",(ident,)).fetchone() or db.execute("select count(*) from push_devices").fetchone()[0]<MAX_DEVICES,"Device limit reached")
            db.execute("insert into push_devices(id,endpoint,subscription,prefs) values(?,?,?,?) on conflict(id) do update set endpoint=excluded.endpoint,subscription=excluded.subscription,prefs=excluded.prefs",(ident,sub["endpoint"],json.dumps(sub),json.dumps(prefs)))
    elif action=="prefs":
        prefs=settings(body.get("prefs"))
        check(db.execute("update push_devices set prefs=? where id=?",(json.dumps(prefs),ident)).rowcount==1,"Enable this device first")
    elif action=="test":
        now=int(time.time())
        with db:
            db.execute("begin immediate")
            found=db.execute("select subscription,last_test from push_devices where id=?",(ident,)).fetchone()
            check(found is not None,"Enable this device first")
            check(now-found[1]>=60,"Wait 60 seconds between tests")
            db.execute("update push_devices set last_test=? where id=?",(now,ident))
        result=deliver(db,ident,json.loads(found[0]),"test:"+str(now),payload("RESERVE notifications","Your notification channel is working if you can read this.","test"),conf,ttl=120,now=now)
        return dict(**public_status(db),testResult=result)
    else:
        raise ValueError("Unknown notification action")
    return public_status(db)


def run_scheduler(database, maintenance, stop):
    # One sleeping worker in the existing unprivileged service. No system unit
    # installation, new daemon, or client polling is necessary.
    while not stop.is_set():
        try:
            conf=transport_config()
            if conf and not maintenance.exists():
                with closing(connect(database)) as db:
                    tick(db,dt.datetime.now(dt.timezone.utc),conf)
        except Exception as e:
            # Never log subscriptions, payloads, amounts, or private keys.
            print("Notification scheduler: "+type(e).__name__,flush=True)
        stop.wait(60)
