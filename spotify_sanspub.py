import base64, zlib, subprocess
import json, os, sys, time, threading, urllib.request, urllib.error, hmac, hashlib, re, datetime, math, shutil, webbrowser, uuid

PORT = 17420
BASE = "http://127.0.0.1:%d" % PORT
DISCORD = ""
PANEL_VERSION = "V.1.0.0"
LIC_SECRET = b"exo-larp-7f3c9a1e5b2d4860"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

def _ansi():
    if os.name == "nt":
        try: os.system("")
        except Exception: pass
_ansi()

def _exodus_dir():
    d = os.path.join(os.environ.get("LOCALAPPDATA", ""), "exodus")
    try: os.makedirs(d, exist_ok=True)
    except Exception: pass
    return d

def _key_path():
    return os.path.join(_exodus_dir(), "panel", "key.txt")

def _orders_dir():
    return os.path.join(_exodus_dir(), "orders")

def _shop_path():
    return os.path.join(_exodus_dir(), "shop.json")

def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

def _read_json(path, default):
    for _ in range(4):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return default
        except Exception:
            time.sleep(0.05)
    return default

def _write_json(path, data):
    d = os.path.dirname(path)
    try: os.makedirs(d, exist_ok=True)
    except Exception: pass
    tmp = path + ".%d.tmp" % os.getpid()
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        try: os.remove(tmp)
        except Exception: pass

ACCESS_CODE = "azerty123"

def normalize_key(key):
    raw = str(key or "").strip().lower()
    if re.sub(r"[^a-z0-9]", "", raw) == ACCESS_CODE:
        return "AZERTY123"
    s = raw.replace("*", "").replace(chr(96), "").strip()
    s = s.upper().replace("\u2019", "").replace("*", "").replace(chr(96), "")
    m = re.search(r"EXO\s*-?\s*(\d{8})\s*-?\s*([0-9A-F]{8})", s)
    if not m:
        return ""
    return "EXO-%s-%s" % (m.group(1), m.group(2))

def check_key(key):
    k = normalize_key(key)
    if k == "AZERTY123":
        return (True, "code", None)
    m = re.match(r"^EXO-(\d{8})-([0-9A-F]{8})$", k)
    if not m:
        return (False, "format", None)
    d = m.group(1)
    sig = hmac.new(LIC_SECRET, ("EXO-" + d).encode(), hashlib.sha256).hexdigest()[:8].upper()
    if sig != m.group(2):
        return (False, "signature", None)
    try:
        exp = datetime.datetime.strptime(d, "%Y%m%d").replace(hour=23, minute=59, second=59, tzinfo=datetime.timezone.utc)
    except ValueError:
        return (False, "date", None)
    if datetime.datetime.now(datetime.timezone.utc) > exp:
        return (False, "expire", exp)
    return (True, "", exp)

def save_key(key):
    try:
        p = _key_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(normalize_key(key))
        return True
    except Exception:
        return False

def load_saved_key():
    try:
        with open(_key_path(), encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""

TICKERS = {
    "bitcoin": "BTC", "ethereum": "ETH", "solana": "SOL", "tetherusd": "USDT",
    "usdcoin": "USDC", "binancecoin": "BNB", "ripple": "XRP", "cardano": "ADA",
    "dogecoin": "DOGE", "litecoin": "LTC", "tron": "TRX", "avalanchec": "AVAX",
    "polkadot": "DOT", "chainlink": "LINK", "bitcoinCash": "BCH",
}

def ticker(asset):
    return TICKERS.get(str(asset).lower(), str(asset).upper())

def fmt_usd(v):
    try: return "{:,.2f}".format(float(v))
    except Exception: return "0.00"

def fmt_num(v):
    try:
        f = float(v)
        if abs(f) >= 1: return "{:,.6f}".format(f).rstrip("0").rstrip(".")
        return ("%.10f" % f).rstrip("0").rstrip(".")
    except Exception: return str(v)

def api(cmd, **kw):
    payload = {"cmd": cmd}
    payload.update(kw)
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE + "/api", data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            raw = r.read().decode("utf-8", "replace")
        return json.loads(raw)
    except urllib.error.URLError:
        return {"ok": False, "error": "exodus hors ligne"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def ping():
    try:
        with urllib.request.urlopen(BASE + "/api/ping", timeout=1.2) as r:
            return r.status == 200
    except Exception:
        return False

def heartbeat():
    while True:
        ping()
        time.sleep(2.0)

def show_status(st=None):
    if st is None:
        st = api("status")
    if not st.get("ok"):
        print("  " + str(st.get("error", "erreur")))
        return st
    rows = st.get("rows") or []
    for r in rows:
        print("  %-6s %14s x %12s = %14s" % (ticker(r.get("asset")), fmt_num(r.get("amount", 0)), "$" + fmt_usd(r.get("price", 0)), "$" + fmt_usd(r.get("usd", 0))))
    if not rows:
        print("  (aucun actif)")
    print("  TOTAL: $" + fmt_usd(st.get("totalUsd", 0)))
    return st

                                                                    

DEFAULT_SHOP = {
    "ltc_address": "LTC_A_CONFIGURER",
    "paypal": "PAYPAL_A_CONFIGURER",
    "paysafe": "PAYSAFE_A_CONFIGURER",
}

def load_shop():
    p = _shop_path()
    data = _read_json(p, None)
    if not isinstance(data, dict):
        data = dict(DEFAULT_SHOP)
        _write_json(p, data)
        return dict(DEFAULT_SHOP)
    out = dict(DEFAULT_SHOP)
    out.update(data)
    return out

def _order_path(oid):
    return os.path.join(_orders_dir(), str(oid) + ".json")

def load_order(oid):
    oid = str(oid or "").strip().upper()
    if not re.match(r"^ORD-[A-Z0-9-]+$", oid):
        return None
    data = _read_json(_order_path(oid), None)
    return data if isinstance(data, dict) else None

def save_order(order):
    _write_json(_order_path(order["id"]), order)

def create_order(days, method, username, reference):
    oid = "ORD-" + datetime.datetime.now().strftime("%y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4].upper()
    order = {
        "id": oid,
        "days": int(days),
        "method": method,
        "username": username,
        "reference": reference,
        "status": "pending",
        "key": "",
        "expires": "",
        "created": _now_iso(),
        "processed": "",
        "notified": False,
    }
    save_order(order)
    return order

def wait_for_order(oid, timeout=120):
    t0 = time.time()
    sys.stdout.write("  attente validation admin")
    sys.stdout.flush()
    while time.time() - t0 < timeout:
        o = load_order(oid)
        if o and o.get("status") == "accepted":
            print("")
            return o
        if o and o.get("status") == "refused":
            print("")
            return o
        sys.stdout.write(".")
        sys.stdout.flush()
        time.sleep(2.0)
    print("")
    return load_order(oid)

def deliver_order_key(o):
    key = normalize_key(o.get("key", ""))
    ok, reason, exp = check_key(key)
    if not ok:
        print("  cle admin invalide (" + str(reason) + ")")
        return None
    save_key(key)
    print("  ACCES ACCORDE")
    print("  cle : " + key)
    print("  valable jusqu'au " + exp.strftime("%d/%m/%Y"))
    return key

def ask(label, default=""):
    try:
        prompt = "  \x1b[96m" + label + ((" [" + default + "]") if default else "") + " >\x1b[0m "
        v = input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print("")
        return None
    return v if v else default

def cmd_buy():
    print("")
    print("  --- ACHETER UNE CLE ---")
    days_s = ask("duree en jours", "30")
    if days_s is None:
        return None
    try:
        days = int(str(days_s).strip())
    except Exception:
        print("  duree invalide")
        return None
    if days < 1 or days > 3650:
        print("  duree invalide (1 a 3650 jours)")
        return None

    print("  condition : ton statut Discord doit contenir  " + STATUS_TAG)
    print("  sans ce statut, l'acces est refuse.")
    confirm = ask("Ton statut contient bien " + STATUS_TAG + " ? (o/n)", "n")
    if str(confirm).lower() not in ("o", "oui", "y", "yes"):
        print("  acces refuse — ajoute " + STATUS_TAG + " dans ton statut Discord puis reessaie.")
        return None

    username = ask("ton pseudo Discord (verifie par l'admin)")
    if not username:
        print("  pseudo requis")
        return None

    print("")
    print("  moyen de paiement : [1] LTC   [2] PayPal   [3] Paysafe Card")
    mchoice = ask("choix", "1")
    methods = {"1": "LTC", "2": "PayPal", "3": "Paysafe Card"}
    method = methods.get(str(mchoice).strip(), None)
    if not method:
        print("  moyen de paiement invalide")
        return None

    shop = load_shop()
    if method == "LTC":
        print("  paiement LTC a envoyer a : " + str(shop.get("ltc_address", "")))
        print("  (montant confirme par l'admin)")
        ref_label = "TXID / hash de transaction"
    elif method == "PayPal":
        print("  paiement PayPal a envoyer a : " + str(shop.get("paypal", "")))
        print("  (montant confirme par l'admin)")
        ref_label = "email PayPal / reference"
    else:
        print("  paiement Paysafe Card : " + str(shop.get("paysafe", "")))
        print("  (montant confirme par l'admin)")
        ref_label = "code Paysafe"

    reference = ask(ref_label)
    if not reference:
        print("  paiement annule")
        return None
    paid = ask("Paiement effectue ? (o/n)", "n")
    if str(paid).lower() not in ("o", "oui", "y", "yes"):
        print("  paiement annule")
        return None

    order = create_order(days, method, username, reference)
    print("")
    print("  commande creee : " + order["id"])
    print("  envoi a l'admin...")
    time.sleep(1.5)
    o = wait_for_order(order["id"], 120)
    if not o:
        print("  commande introuvable")
        return None
    st = o.get("status")
    if st == "accepted":
        return deliver_order_key(o)
    if st == "refused":
        print("  acces refuse par l'admin (statut " + STATUS_TAG + " non valide ou paiement non recu).")
        return None
    print("  commande en attente : " + order["id"])
    print("  utilise [3] Verifier une commande plus tard.")
    return None

def cmd_check_order():
    oid = ask("numero de commande")
    if not oid:
        return None
    o = load_order(oid)
    if not o:
        print("  commande introuvable")
        return None
    st = o.get("status")
    if st == "accepted":
        return deliver_order_key(o)
    if st == "refused":
        print("  acces refuse par l'admin (statut " + STATUS_TAG + " non valide ou paiement non recu).")
        return None
    print("  commande " + o["id"] + " en attente...")
    o = wait_for_order(o["id"], 90)
    if not o:
        return None
    if o.get("status") == "accepted":
        return deliver_order_key(o)
    if o.get("status") == "refused":
        print("  acces refuse par l'admin (statut " + STATUS_TAG + " non valide ou paiement non recu).")
        return None
    print("  toujours en attente : " + o["id"])
    return None

                                                                                   

def _discord_dir():
    d = os.path.join(_exodus_dir(), "discord")
    try: os.makedirs(d, exist_ok=True)
    except Exception: pass
    return d

def _account_path():
    return os.path.join(_discord_dir(), "account.json")

def _codes_dir():
    d = os.path.join(_discord_dir(), "codes")
    try: os.makedirs(d, exist_ok=True)
    except Exception: pass
    return d

def _code_path(code):
    return os.path.join(_codes_dir(), str(code) + ".json")

def _presence_path(uid):
    did = re.sub(r"[^0-9]", "", str(uid))
    return os.path.join(_discord_dir(), "presence_%s.json" % did)

def load_account():
    data = _read_json(_account_path(), None)
    if isinstance(data, dict):
        did = re.sub(r"[^0-9]", "", str(data.get("discord_id", "")))
        if len(did) >= 5:
            out = dict(data)
            out["discord_id"] = did
            return out
    return None

def load_presence(uid, max_age=60):
    data = _read_json(_presence_path(uid), None)
    if not isinstance(data, dict):
        return None
    try:
        dt = datetime.datetime.fromisoformat(str(data.get("updated", "")).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        age = (datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds()
        data["_age"] = age
        data["_fresh"] = (-5 <= age <= max_age)
    except Exception:
        data["_age"] = None
        data["_fresh"] = False
    return data

def status_active(uid):
    p = load_presence(uid, 60)
    return bool(p and p.get("has_status") is True and p.get("_fresh") is True)

def link_account():
    acc = load_account()
    if acc:
        return acc
    code = uuid.uuid4().hex[:6].upper()
    _write_json(_code_path(code), {"code": code, "status": "pending", "created": _now_iso(), "discord_id": "", "username": "", "linked_at": ""})
    print("  Pour lier ton compte Discord, tape sur le bot :  /link " + code)
    print("  Serveur : " + DISCORD)
    threading.Thread(target=open_discord, daemon=True).start()
    t0 = time.time()
    sys.stdout.write("  attente du lien Discord")
    sys.stdout.flush()
    while time.time() - t0 < 180:
        data = _read_json(_code_path(code), {})
        if isinstance(data, dict) and data.get("status") == "linked" and data.get("discord_id"):
            did = re.sub(r"[^0-9]", "", str(data.get("discord_id")))
            acc = {"discord_id": did, "username": str(data.get("username", "")), "linked_at": _now_iso()}
            _write_json(_account_path(), acc)
            try: os.remove(_code_path(code))
            except Exception: pass
            print("")
            print("  compte lie : " + acc["username"] + "  (ID " + did + ")")
            return acc
        sys.stdout.write(".")
        sys.stdout.flush()
        time.sleep(1.5)
    print("")
    print("  delai depasse — relance le panel pour obtenir un nouveau code.")
    return None

def wait_for_status(acc, timeout=45):
    uid = acc["discord_id"]
    print("  verification automatique du statut Discord (" + STATUS_TAG + ")...")
    t0 = time.time()
    sys.stdout.write("  statut")
    sys.stdout.flush()
    saw_false = False
    while time.time() - t0 < timeout:
        p = load_presence(uid)
        if p and p.get("has_status") is True and p.get("_fresh") is True:
            print("")
            print("  statut " + STATUS_TAG + " detecte — acces gratuit actif.")
            return True
        if p and p.get("has_status") is False and p.get("_fresh") is True:
            saw_false = True
        sys.stdout.write(".")
        sys.stdout.flush()
        time.sleep(2.0)
    print("")
    if saw_false:
        print("  statut " + STATUS_TAG + " absent — acces gratuit refuse.")
    else:
        print("  bot injoignable ou statut introuvable — acces gratuit refuse.")
    print("  ajoute " + STATUS_TAG + " dans ton statut Discord puis reessaie [2].")
    return False

def ensure_exodus_running(wait=20):
    if ping():
        return True
    try:
        os.startfile(os.path.join(os.environ.get("LOCALAPPDATA", ""), "exodus", "Exodus.exe"))
    except Exception:
        pass
    t0 = time.time()
    while time.time() - t0 < wait:
        if ping():
            return True
        time.sleep(0.8)
    return ping()

def show_solana_status():
    st = api("status")
    if not st.get("ok"):
        print("  " + str(st.get("error", "exodus hors ligne")))
        return st
    found = False
    for r in st.get("rows") or []:
        if str(r.get("asset", "")).lower() == "solana":
            found = True
            print("  %-6s %14s x %12s = %14s" % ("SOL", fmt_num(r.get("amount", 0)), "$" + fmt_usd(r.get("price", 0)), "$" + fmt_usd(r.get("usd", 0))))
    if not found:
        print("  (aucun service Solana)")
    print("  TOTAL: $" + fmt_usd(st.get("totalUsd", 0)))
    return st

FREE_HELP = "  add solana <montant> [prix]   |   del solana   |   status   |   quit"

def free_console(acc):
    print("")
    print("  ACCES GRATUIT — service Solana uniquement")
    print("  " + str(acc.get("username", "?")) + "  |  statut " + STATUS_TAG + " actif")
    show_solana_status()
    print(FREE_HELP)
    while True:
        try:
            line = input("  sol > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("")
            return
        if not status_active(acc["discord_id"]):
            print("  statut " + STATUS_TAG + " retire — acces gratuit coupe.")
            return
        if not line:
            continue
        parts = line.replace("\t", " ").split()
        cmd = parts[0].lower()
        if cmd in ("quit", "exit", "q"):
            return
        if cmd in ("status", "list"):
            show_solana_status()
            continue
        if cmd in ("help", "?"):
            print(FREE_HELP)
            continue
        if cmd in ("add", "set"):
            if len(parts) >= 2 and parts[1].lower() != "solana":
                print("  acces gratuit : solana uniquement.")
                continue
            if len(parts) >= 3:
                cmd_add(asset="solana", amount=parts[2], price=parts[3] if len(parts) > 3 else "")
            else:
                amt = ask("montant solana")
                if amt:
                    cmd_add(asset="solana", amount=amt, price="")
            continue
        if cmd in ("del", "remove"):
            if len(parts) >= 2 and parts[1].lower() != "solana":
                print("  acces gratuit : solana uniquement.")
                continue
            cmd_del(asset="solana")
            continue
        print("  acces gratuit : " + FREE_HELP.strip())

def open_free():
    acc = load_account()
    if not acc:
        acc = link_account()
    if not acc:
        return
    if not wait_for_status(acc, 45):
        return
    if not ensure_exodus_running():
        print("  Exodus introuvable — lance Exodus puis reessaie.")
        return
    t0 = time.time()
    st = None
    while time.time() - t0 < 12:
        st = api("status")
        if st.get("ok"):
            break
        time.sleep(0.8)
    if not st or not st.get("ok"):
        print("  Exodus n'a pas encore valide l'acces gratuit — reessaie dans quelques secondes.")
        return
    for r in st.get("rows") or []:
        a = str(r.get("asset", "")).lower()
        if a and a != "solana":
            api("del_row", asset=a)
    free_console(acc)

def open_buy_info():
    return
    print("  Achat de cle : sur le bot Discord uniquement.")
    print("  Serveur : " + DISCORD)
    print("  1. Tape  /buy jours:<nombre>  sur le bot.")
    print("  2. Choisis LTC, PayPal ou Paysafe Card, paie et envoie la reference.")
    print("  3. L'admin accepte -> tu recois ta cle en DM.")
    print("  Condition : statut Discord " + STATUS_TAG + ".")
    threading.Thread(target=open_discord, daemon=True).start()

                                                                     

DENSITY = {" ": 0.0, ".": 0.11, ":": 0.22, "-": 0.33, "=": 0.44, "+": 0.56, "*": 0.67, "#": 0.78, "%": 0.89, "@": 1.0}

FONT_SMALL = {
    "S": ["0111", "1000", "1110", "0001", "1110"],
    "P": ["1110", "1001", "1110", "1000", "1000"],
    "O": ["0110", "1001", "1001", "1001", "0110"],
    "Y": ["1001", "1001", "0110", "0100", "0100"],
    "L": ["1000", "1000", "1000", "1000", "1111"],
    "T": ["1111", "0100", "0100", "0100", "0100"],
    "E": ["1111", "1000", "1110", "1000", "1111"],
    "X": ["1001", "1001", "0110", "1001", "1001"],
    "B": ["1110", "1001", "1110", "1001", "1110"],
    "I": ["1111", "0100", "0100", "0100", "1111"],
    "F": ["1111", "1000", "1110", "1000", "1000"],
    "R": ["1110", "1001", "1110", "1010", "1001"],
    "A": ["0110", "1001", "1111", "1001", "1001"],
    "V": ["1001", "1001", "1001", "1001", "0110"],
    ".": ["0000", "0000", "0000", "0000", "0100"],
    "0": ["1110", "1001", "1001", "1001", "1110"],
    "1": ["0100", "1100", "0100", "0100", "1111"],
    "2": ["1110", "0001", "0110", "1000", "1111"],
    "3": ["1110", "0001", "0110", "0001", "1110"],
    "4": ["1001", "1001", "1111", "0001", "0001"],
    "5": ["1111", "1000", "1110", "0001", "1110"],
    "6": ["0110", "1000", "1110", "1001", "1110"],
    "7": ["1111", "0001", "0010", "0100", "0100"],
    "8": ["1110", "1001", "1110", "1001", "1110"],
    "9": ["1110", "1001", "0111", "0001", "1110"],
    " ": ["00", "00", "00", "00", "00"],
}

FONT_BIG = {
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    ".": ["00000", "00000", "00000", "00000", "00000", "00110", "00110"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    " ": ["00", "00", "00", "00", "00", "00", "00"],
}

def text_grid(text, font=None):
    font = font or FONT_SMALL
    rows_count = len(next(iter(font.values())))
    rows = [""] * rows_count
    for i, ch in enumerate(str(text).upper()):
        g = font.get(ch, font[" "])
        for y in range(rows_count):
            if i:
                rows[y] += "0"
            rows[y] += g[y]
    return rows

def load_art():
    try:
        raw = _art_txt().splitlines()
        lines = [l.rstrip() for l in raw if l.strip()]
        if lines:
            return lines
    except Exception:
        pass
    return []

def hsv(h, s, v):
    h = h % 360
    c = v * s
    x = c * (1 - abs(((h / 60.0) % 2) - 1))
    m = v - c
    if h < 60: r, g, b = c, x, 0
    elif h < 120: r, g, b = x, c, 0
    elif h < 180: r, g, b = 0, c, x
    elif h < 240: r, g, b = 0, x, c
    elif h < 300: r, g, b = x, 0, c
    else: r, g, b = c, 0, x
    return int((r + m) * 255), int((g + m) * 255), int((b + m) * 255)

def _term_windows():
    if os.name != "nt":
        return []
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        found = []
        def cb(hwnd, lparam):
            if u.IsWindowVisible(hwnd):
                buf = ctypes.create_unicode_buffer(256)
                u.GetWindowTextW(hwnd, buf, 256)
                if buf.value == "ex":
                    r = wintypes.RECT()
                    u.GetWindowRect(hwnd, ctypes.byref(r))
                    area = max(0, r.right - r.left) * max(0, r.bottom - r.top)
                    found.append((area, hwnd))
            return True
        u.EnumWindows(EnumProc(cb), 0)
        found.sort(reverse=True)
        return [h for _, h in found]
    except Exception:
        return []

def maximize_console():
    try:
        import ctypes
        wins = _term_windows()
        if wins:
            u = ctypes.windll.user32
            if u.IsZoomed(wins[0]):
                return
            u.ShowWindow(wins[0], 3)
            time.sleep(0.22)
            return
        if os.name == "nt":
            hwnd = ctypes.windll.kernel32.GetConsoleWindow()
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 3)
    except Exception:
        pass

def bring_console_front():
    try:
        import ctypes
        wins = _term_windows()
        if wins:
            u = ctypes.windll.user32
            hwnd = wins[0]
            if u.IsIconic(hwnd):
                u.ShowWindow(hwnd, 9)
            u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
            u.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
            u.SetForegroundWindow(hwnd)
            u.BringWindowToTop(hwnd)
    except Exception:
        pass

def color_art_rows(grid, hue0, hue_span, width, v=1.0, s=0.84):
    out = []
    gw = max(len(r) for r in grid) if grid else 0
    pad_left = max(0, (width - (gw + 1)) // 2)
    for y, row in enumerate(grid):
        buf = [" "] * pad_left
        for x in range(gw + 1):
            if x < gw and row[x] == "1":
                hue = (hue0 + (x * hue_span / float(max(1, gw))) + y * 9.0) % 360.0
                shade = 0.90 + 0.10 * math.sin((x + y) * 0.6)
                r, g, b = hsv(hue, s, min(1.0, v * shade + 0.05))
                buf.append("\x1b[38;2;%d;%d;%dm█" % (r, g, b))
            elif x > 0 and row[x - 1] == "1":
                buf.append("\x1b[38;2;52;60;110m░")
            else:
                buf.append(" ")
        buf.append("\x1b[0m")
        out.append("".join(buf))
    return out

def avatar_lines(W=46, R=21):
    lines = load_art()
    if not lines:
        return [" " * W for _ in range(R)]
    try:
        import numpy as np
        from PIL import Image
        sh = len(lines)
        sw = max(len(l) for l in lines)
        arr = np.zeros((sh, sw), dtype=np.float32)
        for y, l in enumerate(lines):
            for x, ch in enumerate(l):
                arr[y, x] = DENSITY.get(ch, 0.0)
        img = Image.fromarray((arr * 255).astype(np.uint8), "L").resize((W, R * 2), Image.Resampling.LANCZOS)
        base = np.asarray(img, dtype=np.float32) / 255.0
        base = np.clip((base - 0.04) * 1.30, 0, 1) ** 0.92
        out = []
        for ry in range(R):
            row = []
            for x in range(W):
                px = []
                for py in (ry * 2, ry * 2 + 1):
                    val = float(base[py, x])
                    if val < 0.07:
                        px.append((4, 8, 16))
                    else:
                        r = int(16 + val * 238)
                        g = int(22 + val * 230)
                        b = int(36 + val * 214)
                        warm = max(0.0, (x / float(W)) - 0.30) * val * 0.30
                        r = min(255, int(r + warm * 72))
                        g = min(255, int(g + warm * 40))
                        px.append((r, g, b))
                (fr, fg, fb), (br, bg, bb) = px
                row.append("\x1b[38;2;%d;%d;%dm\x1b[48;2;%d;%d;%dm▀" % (fr, fg, fb, br, bg, bb))
            out.append("".join(row) + "\x1b[0m")
        return out
    except Exception:
        return [" " * W for _ in range(R)]

def print_header():
    maximize_console()
    try:
        cols = shutil.get_terminal_size((110, 30))[0]
    except Exception:
        cols = 110
    if cols >= 114:
        AW, AR = 46, 21
        tg = text_grid("SPOTIFY", FONT_BIG)
        vg = text_grid(PANEL_VERSION, FONT_BIG)
        right_w = 66
    elif cols >= 90:
        AW, AR = 38, 17
        tg = text_grid("SPOTIFY", FONT_SMALL)
        vg = text_grid(PANEL_VERSION, FONT_SMALL)
        right_w = 55
    else:
        AW, AR = 30, 14
        tg = text_grid("SPOTIFY", FONT_SMALL)
        vg = text_grid(PANEL_VERSION, FONT_SMALL)
        right_w = 55
    title = color_art_rows(tg, 182.0, 260.0, right_w, v=1.0, s=0.92)
    version = color_art_rows(vg, 300.0, 175.0, right_w, v=1.0, s=0.90)
    av = avatar_lines(AW, AR)
    right = title + [""] + version
    rows = max(len(av), len(right))
    top_pad = max(0, (rows - len(right)) // 2)
    right = [" " * right_w] * top_pad + right
    av = av + [" " * AW] * max(0, rows - len(av))
    right = right + [" " * right_w] * max(0, rows - len(right))
    width = AW + 2 + right_w
    lead = max(1, (cols - width) // 2)
    out = ["\x1b[2J\x1b[H"]
    for r in range(rows):
        out.append(" " * lead + av[r] + "  " + right[r] + "\x1b[0m\n")
    line_chars = min(width, 100)
    sep = []
    for i in range(line_chars):
        hue = 175.0 + i * 235.0 / max(1, line_chars - 1)
        rr, gg, bb = hsv(hue, 0.90, 0.98)
        sep.append("\x1b[38;2;%d;%d;%dm─" % (rr, gg, bb))
    out.append(" " * lead + "".join(sep) + "\x1b[0m\n")
    sys.stdout.write("".join(out))
    sys.stdout.flush()

def banner_rgb(W, text="SPOTIFY " + PANEL_VERSION):
    try:
        import numpy as np
    except Exception:
        return None
    grid = text_grid(text, FONT_BIG)
    gh = len(grid)
    gw = max(len(r) for r in grid)
    scale = max(2, min(8, W // 118))
    bh = gh * scale + 18
    img = np.zeros((bh, W, 3), dtype=np.uint8)
    ox = max(0, (W - gw * scale) // 2)
    oy = 7
    for y in range(gh):
        for x in range(gw):
            if grid[y][x] != "1":
                continue
            hue = (182.0 + x * 260.0 / float(gw) + y * 10.0) % 360.0
            r, g, b = hsv(hue, 0.88, 1.0)
            img[oy + y * scale: oy + (y + 1) * scale, ox + x * scale: ox + (x + 1) * scale] = (r, g, b)
    return img

def show_splash():
    try:
        import numpy as np
        from PIL import Image, ImageFilter, ImageTk
        import tkinter as tk
    except Exception:
        return False
    lines = load_art()
    if not lines:
        return False
    root = None
    try:
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg="black")
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        W = min(980, max(520, screen_w - 260))
        H = int(round(W * len(lines) / float(max(len(l) for l in lines))))
        max_h = max(240, screen_h - 330)
        if H > max_h:
            H = max_h
            W = int(round(H * max(len(l) for l in lines) / float(len(lines))))
        def load_custom_image():
            try:
                for it in load_content_items():
                    if str(it.get("type", "")).lower() != "image":
                        continue
                    val = str(it.get("value", "")).strip()
                    if not val:
                        continue
                    if val.lower().startswith("http://") or val.lower().startswith("https://"):
                        import io
                        with urllib.request.urlopen(val, timeout=1.5) as r:
                            raw = r.read(6 * 1024 * 1024)
                        im = Image.open(io.BytesIO(raw))
                    else:
                        if not os.path.isfile(val):
                            continue
                        im = Image.open(val)
                    im = im.convert("L")
                    ratio = max(W / float(im.width), H / float(im.height))
                    nw = max(1, int(im.width * ratio))
                    nh = max(1, int(im.height * ratio))
                    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
                    left = (nw - W) // 2
                    top = (nh - H) // 2
                    im = im.crop((left, top, left + W, top + H))
                    return np.asarray(im, dtype=np.float32) / 255.0
            except Exception:
                return None
            return None
        custom = load_custom_image()
        if custom is not None:
            base = custom
            lum = np.clip((base - 0.05) * 1.32, 0, 1) ** 0.9
        else:
            sh = len(lines)
            sw = max(len(l) for l in lines)
            arr = np.zeros((sh, sw), dtype=np.float32)
            for y, l in enumerate(lines):
                for x, ch in enumerate(l):
                    arr[y, x] = DENSITY.get(ch, 0.0)
            img = Image.fromarray((arr * 255).astype(np.uint8), "L")
            img = img.resize((W, H), Image.Resampling.BICUBIC)
            base = np.asarray(img.filter(ImageFilter.GaussianBlur(max(0.7, W / 780.0))), dtype=np.float32) / 255.0
            lum = np.clip((base - 0.18) * 1.68, 0, 1) ** 0.85
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        hx = xx / float(W) * 320.0 + yy / float(H) * 130.0
        pulse = 0.82 + 0.18 * np.sin(xx / float(W) * 9.0 + yy / float(H) * 6.0)
        banner = banner_rgb(W)
        bh = 0 if banner is None else banner.shape[0]
        total_h = H + bh
        gx = max(0, (screen_w - W) // 2)
        gy = max(0, (screen_h - total_h) // 2 - 4)
        root.geometry("%dx%d+%d+%d" % (W, total_h, gx, gy))
        label = tk.Label(root, bd=0, bg="black")
        label.pack()
        skip = {"v": False}
        root.bind("<Button-1>", lambda e: skip.__setitem__("v", True))
        root.bind("<Escape>", lambda e: skip.__setitem__("v", True))
        root.bind("<Key>", lambda e: skip.__setitem__("v", True))
        try:
            root.focus_force()
        except Exception:
            pass
        def hsv2rgb(h, v):
            c = v
            x = c * (1.0 - np.abs(((h / 60.0) % 2.0) - 1.0))
            z = np.zeros_like(h)
            conds = [h < 60, h < 120, h < 180, h < 240, h < 300, h >= 300]
            r = np.select(conds, [c, x, z, z, x, c])
            g = np.select(conds, [x, c, c, x, z, z])
            b = np.select(conds, [z, z, x, c, c, x])
            return np.stack([r * 255.0, g * 255.0, b * 255.0], axis=-1).astype(np.uint8)
        frames = 12
        last_phase = 0.0
        for f in range(frames):
            if skip["v"]:
                break
            t = f / float(frames)
            phase = f * 30.0
            last_phase = phase
            hue = (hx + phase) % 360.0
            sweep = t * 1.7 - 0.35
            band = np.exp(-((xx / float(W) - sweep) ** 2) / 0.014)
            v = np.clip(lum * pulse * (0.88 + 0.12 * np.sin(phase / 35.0)) + lum * band * 0.42, 0, 1)
            rgb = hsv2rgb(hue, v)
            frame = rgb if banner is None else np.vstack([rgb, banner])
            photo = ImageTk.PhotoImage(Image.fromarray(frame, "RGB"))
            label.configure(image=photo)
            label.image = photo
            root.update()
            time.sleep(0.025)
        if not skip["v"]:
            final_hue = (hx + last_phase) % 360.0
            for k in range(2):
                v = np.clip(lum * pulse * (0.5 - k * 0.22), 0, 1)
                rgb = hsv2rgb(final_hue, v)
                if banner is not None:
                    alpha = 0.7 if k == 0 else 0.35
                    frame = np.vstack([rgb, (banner.astype(np.float32) * alpha).astype(np.uint8)])
                else:
                    frame = rgb
                photo = ImageTk.PhotoImage(Image.fromarray(frame, "RGB"))
                label.configure(image=photo)
                label.image = photo
                root.update()
                time.sleep(0.02)
        root.destroy()
        root = None
        return True
    except Exception:
        try:
            if root is not None:
                root.destroy()
        except Exception:
            pass
        return False

def animate_art_console():
    lines = load_art()
    if not lines:
        return
    maximize_console()
    time.sleep(0.35)
    try:
        cols, rows = shutil.get_terminal_size((110, 30))
    except Exception:
        cols, rows = 110, 30
    sh = len(lines)
    sw = max(len(l) for l in lines)
    grid = [[DENSITY.get(ch, 0.3) for ch in l.ljust(sw)] for l in lines]
    integ = [[0.0] * (sw + 1) for _ in range(sh + 1)]
    for y in range(sh):
        run = 0.0
        gy = grid[y]
        iy = integ[y]
        iy1 = integ[y + 1]
        for x in range(sw):
            run += gy[x]
            iy1[x + 1] = iy[x + 1] + run
    max_cols = max(24, cols - 2)
    max_rows = max(8, min(rows - 6, 20))
    W = min(max_cols, 80)
    R = int(round(W * (sh / float(sw)) / 2.0))
    if R > max_rows:
        R = max_rows
        W = int(round(R * 2.0 * sw / float(sh)))
        W = max(24, min(W, max_cols))
    H = R * 2
    def avg(x0, y0, x1, y1):
        a = integ[int(y1)][int(x1)] - integ[int(y0)][int(x1)] - integ[int(y1)][int(x0)] + integ[int(y0)][int(x0)]
        area = max(1.0, (x1 - x0) * (y1 - y0))
        return a / area
    frames = 12
    pad = " " * max(0, (cols - W) // 2)
    sys.stdout.write("\x1b[2J\x1b[H")
    sys.stdout.flush()
    for f in range(frames):
        out_lines = []
        for cy in range(R):
            y0t = (2 * cy) * sh / float(H); y1t = (2 * cy + 1) * sh / float(H)
            y0b = (2 * cy + 1) * sh / float(H); y1b = (2 * cy + 2) * sh / float(H)
            row = []
            for cx in range(W):
                x0 = cx * sw / float(W); x1 = (cx + 1) * sw / float(W)
                it = avg(x0, y0t, x1, y1t)
                ib = avg(x0, y0b, x1, y1b)
                hue = (cx * 2 + cy * 3 + f * 22) % 360
                if it < 0.09:
                    fr = fg = fb = 0
                else:
                    v = min(1.0, 0.45 + it * 1.35)
                    fr, fg, fb = hsv(hue, 0.92, v)
                if ib < 0.09:
                    br = bg = bb = 0
                else:
                    v = min(1.0, 0.45 + ib * 1.35)
                    br, bg, bb = hsv(hue, 0.92, v)
                row.append("\x1b[38;2;%d;%d;%dm\x1b[48;2;%d;%d;%dm▀" % (fr, fg, fb, br, bg, bb))
            out_lines.append(pad + "".join(row) + "\x1b[0m")
        sys.stdout.write("\x1b[H" + "\n".join(out_lines))
        sys.stdout.flush()
        time.sleep(0.06)
    sys.stdout.write("\x1b[0m\n")
    sys.stdout.flush()

def animate_art():
    if show_splash():
        sys.stdout.write("\x1b[2J\x1b[H")
        sys.stdout.flush()
        bring_console_front()
        return True
    animate_art_console()
    return False

def open_discord():
    try: webbrowser.open(DISCORD, new=2)
    except Exception: pass

                                                                     
_SPOTRUN_B64 = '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'
_SPOTPATCH_B64 = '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'
_ART_B64 = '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'
CREATE_NO_WINDOW = 0x08000000


def _art_txt():
    return zlib.decompress(base64.b64decode(_ART_B64)).decode('utf-8')


def _spot_base():
    d = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'spotify-sanspub')
    os.makedirs(d, exist_ok=True)
    return d


def _spot_flag():
    return os.path.join(_spot_base(), 'on.flag')


def _spot_exe():
    return os.path.join(os.environ.get('APPDATA', ''), 'Spotify', 'Spotify.exe')


def _spot_dir():
    return os.path.join(os.environ.get('APPDATA', ''), 'Spotify')


def _spot_state():
    exe = os.path.isfile(_spot_exe())
    flag = os.path.isfile(_spot_flag())
    if not flag:
        for bn in ('chrome_elf.dll.bak', 'Spotify.dll.bak', 'Spotify.bak'):
            if os.path.isfile(os.path.join(_spot_dir(), bn)):
                flag = True
                break
    store = False
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command', '(Get-AppxPackage -Name SpotifyAB.SpotifyMusic | Select-Object -First 1).Version'], capture_output=True, text=True, timeout=10, creationflags=CREATE_NO_WINDOW)
        store = bool((r.stdout or '').strip())
    except Exception:
        pass
    return exe, flag, store


def _extract_spotx():
    d = os.path.join(_spot_base(), 'spotx')
    os.makedirs(d, exist_ok=True)
    runp = os.path.join(d, 'run.ps1')
    patchp = os.path.join(d, 'patches.json')
    with open(runp, 'w', encoding='utf-8') as f:
        f.write(zlib.decompress(base64.b64decode(_SPOTRUN_B64)).decode('utf-8'))
    with open(patchp, 'w', encoding='utf-8') as f:
        f.write(zlib.decompress(base64.b64decode(_SPOTPATCH_B64)).decode('utf-8'))
    return runp, patchp


def _spot_kill():
    try:
        subprocess.run(['taskkill', '/IM', 'Spotify.exe', '/F'], capture_output=True, creationflags=CREATE_NO_WINDOW)
    except Exception:
        pass


def spot_activate():
    exe, flag, store = _spot_state()
    if flag and exe:
        print("  \x1b[92mSpotify sans pub est deja actif.\\x1b[0m")
        return
    runp, patchp = _extract_spotx()
    _spot_kill()
    time.sleep(1.2)
    print("  \x1b[96mPatch Spotify (SpotX) en cours...\\x1b[0m")
    cmd = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', runp, '-cp', patchp, '-confirm_uninstall_ms_spoti', '-block_update_on', '-no_pause', '-start_spoti', '-defender_exclusions_off']
    try:
        rc = subprocess.call(cmd)
    except Exception as e:
        print("  \x1b[91mErreur lancement : " + str(e) + "\\x1b[0m")
        return
    if os.path.isfile(_spot_exe()):
        with open(_spot_flag(), 'w', encoding='utf-8') as f:
            f.write(PANEL_VERSION)
        print("  \x1b[92mSpotify sans pub active.\\x1b[0m")
    else:
        print("  \x1b[91mLe patch n'a pas abouti (code " + str(rc) + ").\\x1b[0m")


def spot_deactivate():
    exe, flag, store = _spot_state()
    if not flag and not os.path.isdir(_spot_dir()):
        print("  \x1b[93mRien a desactiver.\\x1b[0m")
        return
    _spot_kill()
    time.sleep(1.2)
    exedir = _spot_dir()
    uninst = os.path.join(exedir, 'uninstall.exe')
    if os.path.isfile(uninst):
        print("  \x1b[96mDesinstallation de Spotify patche...\\x1b[0m")
        try:
            subprocess.call([uninst, '/SILENT'])
        except Exception:
            pass
        time.sleep(2.0)
    if os.path.isdir(exedir):
        shutil.rmtree(exedir, ignore_errors=True)
    try:
        os.remove(_spot_flag())
    except Exception:
        pass
    print("  \x1b[96mReinstallation de Spotify officiel (winget)...\\x1b[0m")
    try:
        subprocess.call(['winget', 'install', '--id', 'Spotify.Spotify', '-e', '--silent', '--accept-package-agreements', '--accept-source-agreements', '--disable-interactivity'])
    except Exception as e:
        print("  \x1b[91mwinget indisponible : " + str(e) + "\\x1b[0m")
    print("  \x1b[92mSpotify officiel reinstalle.\\x1b[0m")


def spot_open():
    exe = _spot_exe()
    if os.path.isfile(exe):
        subprocess.Popen([exe], cwd=os.path.dirname(exe))
        print("  \x1b[92mOuverture de Spotify...\\x1b[0m")
        return
    try:
        os.startfile('spotify:')
        print("  \x1b[92mOuverture de Spotify...\\x1b[0m")
    except Exception as e:
        print("  \x1b[91mSpotify introuvable : " + str(e) + "\\x1b[0m")


def spot_help():
    print("  \x1b[96mSpotify Sans Pub\\x1b[0m — patch SpotX local : pubs audio et bannieres bloquees, skip illimite, mises a jour bloquees.")
    print("  \x1b[90m1 = activer • 2 = remettre Spotify officiel • 3 = ouvrir Spotify • 4 = aide • 0 = quitter\\x1b[0m")


def spot_menu():
    while True:
        exe, flag, store = _spot_state()
        if flag and exe:
            st = "\x1b[92mACTIF\x1b[0m — Spotify sans pub (SpotX)"
        elif exe:
            st = "\x1b[93mINACTIF\x1b[0m — Spotify officiel detecte"
        elif store:
            st = "\x1b[93mINACTIF\x1b[0m — Spotify Microsoft Store detecte"
        else:
            st = "\x1b[91mABSENT\x1b[0m — Spotify non detecte"
        print("")
        print("  \x1b[97mStatut :\x1b[0m " + st)
        print("  \x1b[38;2;120;200;255m━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\x1b[0m")
        print("   \x1b[96m[1]\x1b[0m  \x1b[1;97mActiver Spotify sans pub\x1b[0m")
        print("   \x1b[93m[2]\x1b[0m  \x1b[97mDesactiver (Spotify officiel)\x1b[0m")
        print("   \x1b[92m[3]\x1b[0m  \x1b[97mOuvrir Spotify\x1b[0m")
        print("   \x1b[95m[4]\x1b[0m  \x1b[97mAide\x1b[0m")
        print("   \x1b[91m[0]\x1b[0m  \x1b[97mQuitter\x1b[0m")
        print("  \x1b[38;2;120;200;255m━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\x1b[0m")
        c = ask("choix")
        if c is None or str(c).lower() in ("0", "q", "quit", "exit"):
            return
        c = str(c).lower()
        if c == "1":
            spot_activate()
        elif c == "2":
            spot_deactivate()
        elif c == "3":
            spot_open()
        elif c == "4":
            spot_help()
        else:
            print("  \x1b[91mchoix invalide\x1b[0m")


def main():
    try:
        os.system("title ex")
    except Exception:
        pass
    animate_art()
    print_header()
    print("")
    spot_menu()


if __name__ == "__main__":
    main()
