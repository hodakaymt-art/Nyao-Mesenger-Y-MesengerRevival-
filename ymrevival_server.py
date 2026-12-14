#!/usr/bin/env python3
"""
Yahoo! Messenger Mobile (iOS 2.0.1) revival server.

Emulates, for the original iOS client:
  * mobile.login.yahoo.com : /config/pwtoken_get, /config/pwtoken_login
  * proton2.msg.yahoo.com  : /v1/...  (JSON REST protocol)
plus harmless stubs for the other hosts the app talks to.

Standard library only (Python 3.6+).  Run:  python ymrevival_server.py
Point the device's /etc/hosts at this PC (see README.md).
"""
import argparse, base64, hashlib, hmac, html, json, os, re, secrets, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "ym_data.json")
LOG_FILE = os.path.join(HERE, "ym_server.log")
PROTON_HOST = "proton2.msg.yahoo.com"
WEB_DIR = os.path.join(HERE, "web")      # ブラウザ版(webmessenger)のHTML/CSS/JS
MIME = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".js": "application/javascript; charset=utf-8", ".png": "image/png", ".gif": "image/gif",
        ".jpg": "image/jpeg", ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8"}
# 携帯アプリ用ホストへの "/" アクセスにはWebページを返さない
APP_HOST_PREFIXES = ("proton", "mobile.", "login.", "rest-", "img.", "relay.", "insider.", "submit.", "address.")
ONLINE_TIMEOUT = 150          # seconds without any request => treated as offline
LOCK = threading.RLock()

# ---------------------------------------------------------------- data ----
class Store:
    def __init__(self, path):
        self.path = path
        self.d = {"secret": secrets.token_hex(16), "users": {}, "offline": {}}
        if os.path.exists(path):
            try:
                self.d.update(json.load(open(path, encoding="utf-8")))
            except Exception as e:
                print("could not read", path, e)
        self.save()

    def save(self):
        with LOCK:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.d, f, indent=1)
            os.replace(tmp, self.path)

    @property
    def secret(self):
        return self.d["secret"].encode()

    def hashpw(self, user, pw):
        return hashlib.sha256((self.d["secret"] + user + "\0" + pw).encode()).hexdigest()


class Session:
    def __init__(self, user, sid):
        self.user, self.sid = user, sid
        self.seq = 0
        self.queue = []            # pending notifications
        self.presence = 0          # yahoo presence state (0 = available)
        self.message = ""
        self.last = time.time()
        self.alive = True
        self.ip = ""
        self.web = False           # ブラウザ版(webmessenger)のセッションか
        self.host = ""             # Host header this device uses to reach us (used as the relay address)


STORE = None
SESSIONS = {}          # sid -> Session
BY_USER = {}           # user -> Session (latest)
FT = {}                # file transfer sessions: ftSessionId -> {from, to, files, t}
RELAY = {}             # relay token -> {"data", "name", "event", "t"}
MAX_UPLOAD = 100 * 1024 * 1024
USER_SESSIONS = {}     # user -> [Session] (one per device, e.g. iPhone + Android with the same ID)
LAST_LOGIN_BY_IP = {}  # ip -> user
ANDROID_IPS = set()    # client IPs recognised as the Android app
SRC_BY_IP = {}         # ip -> src of last pwtoken request (Android: "yandr...")
BOTS = {"echobot": "Echo bot - replies with whatever you send",
        "helpbot": "Type 'help' to me"}

def log(*a):
    line = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def norm(uid):
    return uid.strip().lower().split("@")[0] if uid else ""

def all_ids():
    return sorted(set(STORE.d["users"]) | set(BOTS))

def live_sessions(uid):
    return [x for x in USER_SESSIONS.get(uid, []) if x.alive and time.time() - x.last < ONLINE_TIMEOUT]

def get_session(sid, ip="", fallback_user=None):
    """Look up a session; after a server restart, rebuild it from the signed session id."""
    sess = SESSIONS.get(sid)
    if sess or not sid:
        return sess
    who = check_token(sid, "sid")
    user = who.split("|")[0] if who else fallback_user     # old-style sid: trust the cookie / last login of this device
    if user and user in STORE.d["users"]:
        sess = Session(user, sid)
        sess.ip = ip
        SESSIONS[sid] = sess
        USER_SESSIONS[user] = [x for x in USER_SESSIONS.get(user, []) if x.alive] + [sess]
        BY_USER[user] = sess
        log("session restored for", user, sid[:12])
        broadcast_presence(user)
    return sess

def is_online(uid):
    if uid in BOTS:
        return True
    return bool(live_sessions(uid))

def presence_of(uid):
    if uid in BOTS:
        return 0, BOTS[uid]
    ls = live_sessions(uid)
    if ls:
        s = ls[-1]
        if s.presence == 12:          # 「ログインを隠す」(Invisible): 他の人にはオフラインに見せる
            return -1, ""
        return s.presence, s.message
    return -1, ""

# ------------------------------------------------------------ crypto -----
def make_token(user, kind):
    body = base64.urlsafe_b64encode(user.encode()).decode().rstrip("=")
    sig = hmac.new(STORE.secret, (kind + body).encode(), hashlib.sha256).hexdigest()[:20]
    return "%s.%s" % (body, sig)

def check_token(tok, kind):
    try:
        body, sig = tok.split(".")
        good = hmac.new(STORE.secret, (kind + body).encode(), hashlib.sha256).hexdigest()[:20]
        if hmac.compare_digest(sig, good):
            return base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode()
    except Exception:
        pass
    return None


# ------------------------------------------------------------ avatars -----
import zlib, struct
FONT = {  # 5x7 glyphs, rows top to bottom
 "A":"01110 10001 10001 11111 10001 10001 10001","B":"11110 10001 10001 11110 10001 10001 11110",
 "C":"01110 10001 10000 10000 10000 10001 01110","D":"11110 10001 10001 10001 10001 10001 11110",
 "E":"11111 10000 10000 11110 10000 10000 11111","F":"11111 10000 10000 11110 10000 10000 10000",
 "G":"01110 10001 10000 10111 10001 10001 01111","H":"10001 10001 10001 11111 10001 10001 10001",
 "I":"01110 00100 00100 00100 00100 00100 01110","J":"00111 00010 00010 00010 00010 10010 01100",
 "K":"10001 10010 10100 11000 10100 10010 10001","L":"10000 10000 10000 10000 10000 10000 11111",
 "M":"10001 11011 10101 10101 10001 10001 10001","N":"10001 11001 10101 10011 10001 10001 10001",
 "O":"01110 10001 10001 10001 10001 10001 01110","P":"11110 10001 10001 11110 10000 10000 10000",
 "Q":"01110 10001 10001 10001 10101 10010 01101","R":"11110 10001 10001 11110 10100 10010 10001",
 "S":"01111 10000 10000 01110 00001 00001 11110","T":"11111 00100 00100 00100 00100 00100 00100",
 "U":"10001 10001 10001 10001 10001 10001 01110","V":"10001 10001 10001 10001 10001 01010 00100",
 "W":"10001 10001 10001 10101 10101 11011 10001","X":"10001 10001 01010 00100 01010 10001 10001",
 "Y":"10001 10001 01010 00100 00100 00100 00100","Z":"11111 00001 00010 00100 01000 10000 11111",
 "0":"01110 10001 10011 10101 11001 10001 01110","1":"00100 01100 00100 00100 00100 00100 01110",
 "2":"01110 10001 00001 00010 00100 01000 11111","3":"11110 00001 00001 01110 00001 00001 11110",
 "4":"00010 00110 01010 10010 11111 00010 00010","5":"11111 10000 11110 00001 00001 10001 01110",
 "6":"00110 01000 10000 11110 10001 10001 01110","7":"11111 00001 00010 00100 01000 01000 01000",
 "8":"01110 10001 10001 01110 10001 10001 01110","9":"01110 10001 10001 01111 00001 00010 01100"}

def default_avatar(uid, size=96):
    h = hashlib.md5(uid.encode()).digest()
    bg = (60 + h[0] % 140, 60 + h[1] % 140, 60 + h[2] % 140)
    ch = uid[:1].upper()
    rows = [r for r in FONT.get(ch, FONT["O"]).split()]
    sc = size // 12
    ox, oy = (size - 5 * sc) // 2, (size - 7 * sc) // 2
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        for x in range(size):
            px = bg
            gx, gy = (x - ox) // sc, (y - oy) // sc
            if x >= ox and y >= oy and 0 <= gx < 5 and 0 <= gy < 7 and rows[gy][gx] == "1":
                px = (255, 255, 255)
            raw += bytes(px)
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))

def avatar_for(uid):
    up = STORE.d.get("avatars", {}).get(uid)
    if up:
        return base64.b64decode(up["data"]), up["type"]
    return default_avatar(uid), "image/png"

CUR_HOST = [""]

def avatar_ver(uid):
    up = STORE.d.get("avatars", {}).get(uid)
    return up["ver"] if up else "0"

# ----------------------------------------------------- JSON builders -----
CAPS = [{"clientCapability": c} for c in ("richText", "smiley", "buzz", "fileXfer")]

def contact_json(uid):
    st, msg = presence_of(uid)
    c = {"id": uid, "authorized": True, "groups": [{"name": "Friends"}]}
    c["avatarPreference"] = 2
    c["url"] = "http://%s/img/%s.png?v=%s" % (CUR_HOST[0] or "localhost", uid, avatar_ver(uid))
    if st != -1:
        c["presence"] = {"presenceState": st, "presenceMessage": msg or ""}
        c["clientCapabilities"] = CAPS
    return {"contact": c}

def contacts_for(user):
    return [contact_json(u) for u in all_ids() if u != user]

def notify(uid, kind, payload):
    """Queue a notification for user uid."""
    targets = [x for x in USER_SESSIONS.get(uid, []) if x.alive]
    if not targets:
        if kind == "message":                       # keep messages for later
            STORE.d["offline"].setdefault(uid, []).append(payload)
            STORE.save()
        return
    for s in targets:
        s.seq += 1
        p = dict(payload)
        p["sequence"] = s.seq
        s.queue.append({kind: p})

def broadcast_presence(user):
    st, msg = presence_of(user)
    for other in list(USER_SESSIONS):
        if other != user:
            if st == -1:
                notify(other, "logOff", {"buddy": user})
            else:
                notify(other, "buddyStatus", {"sender": user, "presenceState": st,
                                              "presenceMessage": msg or ""})

def deliver_message(sender, target, text):
    ts = int(time.time())
    payload = {"sender": sender, "receiver": target, "msg": text, "timeStamp": ts}
    if target in BOTS:
        reply = bot_reply(target, text)
        notify(sender, "message", {"sender": target, "receiver": sender,
                                   "msg": reply, "timeStamp": int(time.time())})
    elif target in STORE.d["users"]:
        notify(target, "message", payload)
    else:
        log("message to unknown user", target)

def bot_reply(bot, text):
    t = re.sub(r"<[^>]*>|\x1b\[[0-9;]*m", "", text).strip()
    if bot == "helpbot":
        if t.lower() == "help":
            return "Nyao! Messenger revival server. Add accounts by just signing in with a new ID. Talk to echobot to test."
        return "Say 'help' for help."
    return "You said: " + t

# ------------------------------------------------------- HTTP layer -----
class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "YMRevival/1.0"

    def log_message(self, *a):
        pass

    # ---- helpers
    def send(self, code=200, body=b"", ctype="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, separators=(",", ":")).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        items = extra.items() if isinstance(extra, dict) else (extra or [])
        for k, v in items:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def is_android(self):
        ip = self.client_address[0]
        if ".rand=" in self.path:                 # the iOS app always appends .rand=
            return False
        ua = self.headers.get("User-Agent", "")
        if ("Android" in ua or "Dalvik" in ua or SRC_BY_IP.get(ip, "").startswith("yandr")
                or "notifyServerToken" in self.path or "/pushchannel/" in self.path):
            ANDROID_IPS.add(ip)
            return True
        return ip in ANDROID_IPS or self.path.startswith("/v1/")

    def read_chunked(self):
        out = b""
        while True:
            line = self.rfile.readline(65537).strip()
            if not line:
                break
            size = int(line.split(b";")[0], 16)
            if size == 0:
                while self.rfile.readline(65537).strip():      # trailers
                    pass
                break
            out += self.rfile.read(size)
            self.rfile.readline(65537)
        return out

    # ---- file transfer relay: POST /relay?token=..  uploads, GET /relay?token=.. downloads
    def relay(self, q, body):
        tok = q.get("token", "")
        now = time.time()
        for k in [k for k, v in RELAY.items() if now - v["t"] > 900]:      # forget old transfers
            RELAY.pop(k, None)
        ent = RELAY.get(tok)
        if not ent:
            return self.send(404, b"", "text/plain")
        if self.command in ("POST", "PUT"):
            if len(body) > MAX_UPLOAD:
                return self.send(413, b"", "text/plain")
            ent["data"] = body
            ent["event"].set()
            log("relay: stored %d bytes for %s" % (len(body), ent["name"]))
            return self.send(200, b"", "text/plain")
        end = time.time() + 120
        while not ent["event"].wait(1.0):                  # the downloader may arrive before the upload is finished
            if time.time() > end:
                return self.send(504, b"", "text/plain")
        ent["t"] = time.time()
        return self.send(200, ent["data"], "application/octet-stream")

    def filetransfer(self, sess, body):
        try:
            req = json.loads(body.decode("utf8") or "{}")
        except Exception:
            req = {}
        me, other = sess.user, norm(req.get("target", "") or "")
        action, sid = req.get("action"), req.get("ftSessionId", "")
        ok = (lambda: self.send(200, b"", "text/plain")) if self.is_android() else (lambda: self.send(200, {}))

        def host_of(u):
            ls = [x for x in USER_SESSIONS.get(u, []) if x.alive and x.host]
            return ls[-1].host if ls else (self.headers.get("Host") or PROTON_HOST)

        if action == "invite":
            files = [f for f in req.get("files", []) if isinstance(f, dict)]
            if other in BOTS or other not in STORE.d["users"] or not live_sessions(other):   # bot / unknown / offline
                notify(me, "fileTransferInvite", {"sender": other, "receiver": me, "sessionId": sid, "action": 4})
                return ok()
            FT[sid] = {"from": me, "to": other, "files": files, "t": time.time()}
            notify(other, "fileTransferInvite", {
                "sender": me, "receiver": other, "sessionId": sid, "action": 1, "fileCount": len(files),
                "fileInfo": [{"fileName": f.get("fileName", ""), "fileSize": f.get("fileSize", 0)} for f in files]})
            log("filetransfer invite", me, "->", other, [f.get("fileName") for f in files])
        elif action in ("accept", "decline", "cancel"):
            code = {"cancel": 2, "accept": 3, "decline": 4}[action]
            notify(other, "fileTransferInvite", {"sender": me, "receiver": other, "sessionId": sid, "action": code})
            log("filetransfer", action, me, "->", other)
        elif action == "send":                              # the sender asks for a relay slot for one file
            ft = FT.get(sid)
            if not ft or ft["from"] != me:
                return ok()
            fname = req.get("fileName", "")
            token = secrets.token_hex(10)
            RELAY[token] = {"data": b"", "name": fname, "event": threading.Event(), "t": time.time()}
            notify(me, "fileTransferSend", {"sender": ft["to"], "receiver": me, "sessionId": sid, "fileName": fname,
                                            "transferType": 3, "transferTag": host_of(me), "token": token})
            notify(ft["to"], "fileTransferReceive", {"sender": me, "receiver": ft["to"], "sessionId": sid,
                                                     "fileName": fname, "transferType": 3,
                                                     "transferTag": host_of(ft["to"]), "token": token})
            log("filetransfer relay slot", fname, token)
        # "receive" / "receive-continue": nothing to do, the download itself goes to /relay
        return ok()

    def im_cookie(self):
        """Android client wants 'Set-Cookie: IM=..; expires=..; path=/' (needs a ';' after expires)."""
        if not self.is_android():
            return {}
        exp = time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime(time.time() + 3600))
        return {"set-cookie": "IM=%s; expires=%s; path=/" % (secrets.token_hex(8), exp)}

    def err(self, code, ycode, text):
        self.send(code, {"error": {"code": ycode, "detail": text}})

    def session_from_cookie(self):
        m = re.search(r"(?:^|;\s*)Y=([^;]*)", self.headers.get("Cookie", ""))
        if m:
            u = check_token(m.group(1), "Y")
            if u:
                return u
        ip = self.client_address[0]
        return LAST_LOGIN_BY_IP.get(ip) or STORE.d.get("ipuser", {}).get(ip)

    def handle_any(self):
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            body = self.read_chunked()
        else:
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if n else b""
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        shown = u.path + ("?" + u.query[:110] if u.query else "")
        is_relay = u.path == "/relay"
        is_web = (u.path.startswith("/web/") or u.path in ("/", "/index.html") or host.startswith("webmessenger")) \
            and not (host.startswith(APP_HOST_PREFIXES) and not u.path.startswith("/web/"))
        if not (is_web and (u.path.startswith("/web/api/poll") or not u.path.startswith("/web/api/"))):
            log("%s %s %s%s  %s" % (self.client_address[0], self.command, host, shown,
                                    ("<%d bytes>" % len(body) if body else "") if is_relay else
                                    (body[:300].decode("utf8", "replace") if body else "")))
        try:
            if is_relay:
                return self.relay(q, body)
            if is_web:      # ブラウザ版。CUR_HOST(携帯向けのアバターURLに使う)は書き換えない
                return self.web_route(u.path, q, body)
            if host: CUR_HOST[0] = self.headers.get("Host") or host
            m = re.match(r"^(?:/img/|/v1/displayImage/(?:(?:custom|avatar)/[^/]+/|yahoo/)|/avatar/[^/]+/|/custom/[^/]+/)([^/?]+?)(?:\.png)?$", u.path)
            if m and self.command in ("GET", "HEAD"):
                data, ctype = avatar_for(unquote(m.group(1)))
                log("avatar served", unquote(m.group(1)), len(data), "bytes")
                return self.send(200, data, ctype)
            if m and self.command in ("PUT", "POST") and body:
                with LOCK:
                    STORE.d.setdefault("avatars", {})[unquote(m.group(1))] = {
                        "data": base64.b64encode(body).decode(), "type": self.headers.get("Content-Type") or "image/png",
                        "ver": str(int(time.time()))}
                    STORE.save()
                    log("avatar stored", unquote(m.group(1)), len(body), "bytes")
                return self.send(200, b"", "text/plain")
            if host.startswith(("rest-img", "img.", "relay.", "insider.", "submit.")):
                return self.send(404, b"", "text/plain")          # no avatars / uploads yet
            if host.startswith("mobile.login") or host.startswith("login.") or u.path.startswith("/config/"):
                return self.login_server(u.path, q)
            if "/pushchannel/" in u.path:
                return self.pushchannel(q)
            if host.startswith(("proton", "mobile.rest-core")) or u.path.startswith("/v1"):
                with LOCK:
                    return self.proton(u.path, q, body)
            if host.startswith("address."):
                return self.send(200, '<?xml version="1.0" encoding="UTF-8"?><ab/>', "text/xml")
            return self.send(404, b"", "text/plain")
        except Exception as e:                       # never kill the connection silently
            import traceback; log("EXCEPTION", traceback.format_exc())
            self.send(500, {"error": {"code": 0, "detail": str(e)}})

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = handle_any

    # ---- ブラウザ版 (webmessenger) ----
    def web_route(self, path, q, body):
        if path.startswith("/web/api/"):
            return self.web_api(path[len("/web/api/"):], q, body)
        if path.startswith("/img/") or path.startswith("/v1/"):      # アバターなどは通常の処理へ
            m = re.match(r"^/img/([^/?]+?)(?:\.png)?$", path)
            if m and self.command in ("GET", "HEAD"):
                data, ctype = avatar_for(unquote(m.group(1)))
                return self.send(200, data, ctype, extra={"Cache-Control": "no-cache"})
            return self.send(404, b"", "text/plain")
        rel = "index.html" if path in ("/", "/index.html", "/web", "/web/") else \
            (path[len("/web/"):] if path.startswith("/web/") else path.lstrip("/"))
        full = os.path.normpath(os.path.join(WEB_DIR, rel))
        if not full.startswith(WEB_DIR + os.sep) or not os.path.isfile(full):
            if rel == "index.html":      # 画面ファイルが無い: 置き場所の間違いが多いので、場所を教える
                msg = ("<!DOCTYPE html><meta charset=utf-8><title>web files not found</title>"
                       "<body style='font:14px sans-serif;padding:24px;line-height:1.7'>"
                       "<h3>ブラウザ版の画面ファイルが見つかりません / web files not found</h3>"
                       "<p>サーバーは次の場所の <code>index.html</code> を探しました:<br><code>%s</code></p>"
                       "<p><code>ymrevival_server.py</code> と同じフォルダに <code>web</code> フォルダ"
                       "(中に index.html, login.html, ym.css, ym.js, login.js, noavatar.png)を置いてください。</p>"
                       % html.escape(os.path.join(WEB_DIR, "index.html")))
                return self.send(404, msg.encode("utf8"), "text/html; charset=utf-8")
            return self.send(404, b"not found", "text/plain")
        with open(full, "rb") as f:
            data = f.read()
        ctype = MIME.get(os.path.splitext(full)[1].lower(), "application/octet-stream")
        return self.send(200, data, ctype, extra={"Cache-Control": "no-cache"})

    def web_api(self, name, q, body):
        """ブラウザ版用の小さなJSON API。セッション・通知キューは携帯アプリと同じものを使う。"""
        hdr = {"Cache-Control": "no-store"}
        try:
            req = json.loads(body.decode("utf8") or "{}") if body else {}
        except Exception:
            req = {}
        if name == "config":
            return self.send(200, {"defaultId": ARGS.web_user}, extra=hdr)
        if name in ("login", "resume"):
            ip = self.client_address[0]
            remember = False
            if name == "resume":                      # 「サインインを維持」の記憶トークンで入り直す
                who = check_token(str(req.get("token", "")), "webr") or ""
                user, _, pwtag = who.partition("|")
                with LOCK:
                    u = STORE.d["users"].get(user)
                    if not u or not u.get("web") or u["pw"][:8] != pwtag:
                        return self.send(403, {"error": "token", "code": "token"}, extra=hdr)
            else:
                user = norm(req.get("id") or ARGS.web_user)
                pw = req.get("password")
                if not re.fullmatch(r"[a-z0-9_.\-]{1,32}", user or ""):
                    return self.send(400, {"error": "bad id", "code": "badid"}, extra=hdr)
                if not isinstance(pw, str) or not pw:
                    return self.send(400, {"error": "no password", "code": "nopw"}, extra=hdr)
                with LOCK:
                    u = STORE.d["users"].get(user)
                    if u is None:
                        if not ARGS.open:
                            return self.send(403, {"error": "no account", "code": "noacct"}, extra=hdr)
                        # 初回サインイン: 入力したパスワードがそのIDのパスワードになる(ブラウザ専用ID)
                        STORE.d["users"][user] = {"pw": STORE.hashpw(user, pw), "created": int(time.time()),
                                                  "web": True, "pwset": True}
                        STORE.save()
                        log("created web account", user)
                    elif not u.get("web"):
                        return self.send(403, {"error": "app account", "code": "notweb"}, extra=hdr)
                    elif not u.get("pwset"):          # 旧版で作られた(ランダムpwの)ブラウザ用ID: 最初の入力を採用
                        u["pw"], u["pwset"] = STORE.hashpw(user, pw), True
                        STORE.save()
                    elif u["pw"] != STORE.hashpw(user, pw):
                        log("web: bad password for", user)
                        time.sleep(1)                 # 総当たりを少し遅くする
                        return self.send(403, {"error": "bad password", "code": "badpw"}, extra=hdr)
                remember = bool(req.get("remember"))
            with LOCK:
                for old in USER_SESSIONS.get(user, []):      # 同じ端末のブラウザの古いセッションは閉じる
                    if old.web and old.ip == ip:
                        old.alive = False
                sid = make_token(user + "|" + secrets.token_hex(6), "sid")
                sess = Session(user, sid)
                sess.web, sess.ip = True, ip
                USER_SESSIONS[user] = [x for x in USER_SESSIONS.get(user, []) if x.alive] + [sess]
                SESSIONS[sid] = sess
                BY_USER[user] = sess
                for m_ in STORE.d["offline"].pop(user, []):       # 溜まっていたメッセージ
                    notify(user, "message", m_)
                STORE.save()
                broadcast_presence(user)
                log("web %s: %s %s" % (name, user, sid[:12]))
                out = {"sid": sid, "user": user, "av": self.web_av(user), "contacts": self.web_contacts(user)}
                if remember:
                    out["remember"] = make_token(user + "|" + STORE.d["users"][user]["pw"][:8], "webr")
                return self.send(200, out, extra=hdr)

        sid = q.get("sid") or req.get("sid") or ""
        sess = get_session(sid, self.client_address[0])
        if not sess or not sess.alive:
            return self.send(403, {"error": "session expired"}, extra=hdr)
        sess.last = time.time()
        if name == "poll":
            end = time.time() + max(1, min(int(q.get("idle", "20") or 20), 25))
            while True:
                with LOCK:
                    sess.last = time.time()
                    if not sess.alive:
                        return self.send(403, {"error": "session expired"}, extra=hdr)
                    if sess.queue:
                        items, sess.queue = sess.queue, []
                        return self.send(200, {"responses": items}, extra=hdr)
                if time.time() >= end:
                    return self.send(200, {"responses": []}, extra=hdr)
                time.sleep(0.3)
        with LOCK:
            if name == "contacts":
                return self.send(200, {"contacts": self.web_contacts(sess.user)}, extra=hdr)
            if name == "send":
                to, text = norm(req.get("to", "")), req.get("message", "")
                if not to or not isinstance(text, str) or not text.strip():
                    return self.send(400, {"error": "empty"}, extra=hdr)
                deliver_message(sess.user, to, text)
                log("web message %s -> %s" % (sess.user, to))
                return self.send(200, {"ok": 1}, extra=hdr)
            if name == "presence":
                st = req.get("presenceState", 0)
                sess.presence = st if isinstance(st, int) else 0
                sess.message = req.get("presenceMessage", "") or ""
                broadcast_presence(sess.user)
                return self.send(200, {"ok": 1}, extra=hdr)
            if name == "logout":
                sess.alive = False
                broadcast_presence(sess.user)
                log("web logout:", sess.user)
                return self.send(200, {"ok": 1}, extra=hdr)
        return self.send(404, {"error": "unknown api"}, extra=hdr)

    @staticmethod
    def web_av(uid):
        """アップロード済みアバターがあれば、そのバージョン文字列。無ければ空(ブラウザ版は汎用アイコンを出す)。"""
        up = STORE.d.get("avatars", {}).get(uid)
        return up["ver"] if up else ""

    def web_contacts(self, user):
        out = []
        for uid in all_ids():
            if uid == user:
                continue
            st, msg = presence_of(uid)
            out.append({"id": uid, "presence": st, "message": msg or "", "bot": uid in BOTS,
                        "av": self.web_av(uid)})
        return out

    # ---- login.yahoo.com
    def login_server(self, path, q):
        if path.endswith("pwtoken_get"):
            user, pw, src = norm(unquote(q.get("login", ""))), q.get("passwd", ""), q.get("src", "ymsgr")
            SRC_BY_IP[self.client_address[0]] = src
            if not re.fullmatch(r"[a-z0-9_.\-]{1,32}", user or ""):
                return self.send(200, "1235\r\n", "text/plain")        # ID does not exist
            with LOCK:
                u = STORE.d["users"].get(user)
                if u is None:
                    if not ARGS.open:
                        return self.send(200, "1235\r\n", "text/plain")
                    STORE.d["users"][user] = {"pw": STORE.hashpw(user, pw), "created": int(time.time())}
                    STORE.save()
                    log("created account", user)
                elif u["pw"] != STORE.hashpw(user, pw):
                    log("bad password for", user)
                    return self.send(200, "1212\r\n", "text/plain")    # invalid password
            tok = make_token(user, "token")
            return self.send(200, "0\r\n%s=%s\r\npartnerid=%s\r\n" % (src, tok, user), "text/plain")
        if path.endswith("pwtoken_login"):
            user = check_token(q.get("token", ""), "token")
            if not user:
                return self.send(200, "1212\r\n", "text/plain")
            LAST_LOGIN_BY_IP[self.client_address[0]] = user
            STORE.d.setdefault("ipuser", {})[self.client_address[0]] = user     # survives a server restart
            STORE.save()
            crumb = hashlib.md5((user + str(time.time())).encode()).hexdigest()[:16]
            y, t = make_token(user, "Y"), make_token(user, "T")
            # NB: no "Expiration=" line: the client has a default (14 days)
            # Android reads the cookies from Set-Cookie headers, iOS from the body: send both
            return self.send(200, "0\r\ncrumb=%s\r\nY=%s; path=/; domain=.yahoo.com\r\nT=%s; path=/; domain=.yahoo.com\r\n"
                             % (crumb, y, t), "text/plain",
                             extra=[("Set-Cookie", "Y=%s; path=/; domain=.yahoo.com" % y),
                                    ("Set-Cookie", "T=%s; path=/; domain=.yahoo.com" % t)]
                             if q.get("src", "").startswith("yandr") or self.is_android() else None)
        return self.send(200, "0\r\n", "text/plain")

    # ---- Android push channel: GET /v1/pushchannel/<id>?c=&sid=&seq=&idle=
    def pushchannel(self, q):
        sid = q.get("sid", "")
        wait = max(1, min(int(q.get("idle", "25") or 25), 25))
        end = time.time() + wait
        while True:
            with LOCK:
                sess = get_session(sid, self.client_address[0], self.session_from_cookie())
                if not sess or not sess.alive:
                    return self.err(403, 28, "session expired")
                sess.last = time.time()
                if sess.queue:
                    items, sess.queue = sess.queue, []
                    return self.send(200, {"responses": items},
                                     extra={"X-Max-Sequence": str(sess.seq)})
            if time.time() >= end:
                return self.send(200, b"", "application/json; charset=utf-8",
                                 extra={"X-Max-Sequence": str(sess.seq)})
            time.sleep(0.3)

    # ---- proton2.msg.yahoo.com /v1
    def proton(self, path, q, body):
        p = [x for x in path.split("/") if x]
        if p and p[0] == "v1":
            p = p[1:]
        user = self.session_from_cookie()
        sid = q.get("sid", "")
        sess = get_session(sid, self.client_address[0], self.session_from_cookie())
        if sess:
            sess.last = time.time()
            sess.host = self.headers.get("Host") or sess.host
            user = sess.user
        m = self.command
        res = p[0] if p else ""

        if res == "session":
            if len(p) == 2 and p[1] == "keepalive":
                return self.send(200, {}, extra=self.im_cookie())
            if m == "GET" and "c" not in q:                       # crumb request
                crumb = hashlib.md5(((user or "") + "crumb").encode()).hexdigest()[:16]
                return self.send(200, {"loggedIn": 0 if self.is_android() else False, "crumb": crumb})
            if m == "GET":                                         # login info
                return self.send(200, {"profileLoginIds": [{"profileLoginId": user}], "primaryLoginId": user})
            if m == "POST":
                if not user:
                    return self.err(401, 5, "invalid cookies")
                try:
                    req = json.loads(body.decode("utf8") or "{}")
                except Exception:
                    req = {}
                for old in USER_SESSIONS.get(user, []):     # same device logging in again replaces its old session
                    if old.ip == self.client_address[0]:
                        old.alive = False
                sid = make_token(user + "|" + secrets.token_hex(6), "sid")
                s = Session(user, sid)
                s.ip = self.client_address[0]
                s.host = self.headers.get("Host") or ""
                USER_SESSIONS[user] = [x for x in USER_SESSIONS.get(user, []) if x.alive] + [s]
                st = req.get("presenceState", 0)
                s.presence = st if isinstance(st, int) else 0
                s.message = req.get("presenceMessage", "") or ""
                SESSIONS[sid] = s
                BY_USER[user] = s
                for m_ in STORE.d["offline"].pop(user, []):       # pending messages
                    notify(user, "message", m_)
                STORE.save()
                broadcast_presence(user)
                log("login:", user, "session", sid)
                hosthdr = self.headers.get("Host") or PROTON_HOST
                return self.send(200, {"server": hosthdr.split(":")[0], **({"notifyServer": hosthdr} if self.is_android() else {}), "sessionId": sid,
                                       "contacts": contacts_for(user),
                                       "profileLoginIds": [{"profileLoginId": user}],
                                       "primaryLoginId": user}, extra=self.im_cookie())
            if m == "DELETE":
                if sess:
                    sess.alive = False
                    broadcast_presence(sess.user)
                    log("logout:", sess.user)
                return self.send(200, {})
        if not sess:
            return self.err(401, 5, "session expired") if res not in ("", ) else self.send(200, {})

        if res == "filetransfer":
            return self.filetransfer(sess, body)
        if res == "notifications":
            items, sess.queue = sess.queue, []
            return self.send(200, {"@syncStatus": 0, "responses": items})
        if res == "message":
            target = norm(unquote(p[-1])) if len(p) > 1 else ""
            try:
                text = json.loads(body.decode("utf8")).get("message", "")
            except Exception:
                text = ""
            deliver_message(sess.user, target, text)
            if self.is_android():          # Android treats a JSON reply as "send failed"; success = empty 200
                return self.send(200, b"", "text/plain")
            return self.send(200, {})
        if res == "presence" and m == "PUT":
            try:
                req = json.loads(body.decode("utf8"))
            except Exception:
                req = {}
            st = req.get("presenceState", 0)
            sess.presence = st if isinstance(st, int) else 0
            sess.message = req.get("presenceMessage", "") or ""
            broadcast_presence(sess.user)
            return self.send(200, {})
        if res == "presence":
            st, msg = presence_of(sess.user)
            return self.send(200, {"presenceState": st, "presenceMessage": msg})
        if res == "contacts":
            return self.send(200, {"contacts": contacts_for(sess.user)})
        if res == "preferences":
            prefs = STORE.d.setdefault("prefs", {}).setdefault(sess.user, {})
            if m == "PUT":
                try:
                    for it in json.loads(body.decode("utf8")).get("prefs", []):
                        prefs[it.get("key")] = it
                except Exception:
                    pass
                STORE.save()
                return self.send(200, {})
            lst = list(prefs.values())
            return self.send(200, {"prefs": lst, "preferences": lst})
        if res == "ignorelist":
            return self.send(200, {"ignoredUsers": []})
        if res in ("subscription", "alertchannel", "summaries", "groups", "group", "contact",
                   "buddyrequest", "filetransfer", "abuse"):
            if res == "groups" or res == "group":
                return self.send(200, {"groups": [{"name": "Friends"}]})
            return self.send(200, {})
        log("UNHANDLED", m, path)
        return self.send(200, {})

def main():
    global STORE, ARGS
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=80)
    ap.add_argument("--closed", dest="open", action="store_false",
                    help="do not auto-create accounts on first sign-in")
    ap.add_argument("--web-user", default="nyao_taro",
                    help="ブラウザ版のサインイン画面にあらかじめ入れておくID (default: nyao_taro)")
    ap.set_defaults(open=True)
    ARGS = ap.parse_args()
    STORE = Store(DATA_FILE)
    srv = ThreadingHTTPServer((ARGS.host, ARGS.port), Handler)
    srv.daemon_threads = True
    log("YM revival server on %s:%d  (accounts are %s)" % (ARGS.host, ARGS.port,
        "auto-created on first sign-in" if ARGS.open else "closed"))
    if not os.path.isfile(os.path.join(WEB_DIR, "index.html")):
        log("WARNING: %s が見つかりません。web フォルダを ymrevival_server.py と同じ場所に置いてください(ブラウザ版が開けません)"
            % os.path.join(WEB_DIR, "index.html"))
    else:
        log("ブラウザ版: http://localhost%s/" % ("" if ARGS.port == 80 else ":%d" % ARGS.port))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()
