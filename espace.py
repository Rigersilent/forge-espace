# -*- coding: utf-8 -*-
"""Solutions FORGE + espace personnel.

  • /solutions/<token>        parcours : solutions → disponibilités → récapitulatif
  • POST /api/order           enregistre la demande (devis) — pas de paiement en test
  • /espace                   espace personnel (agenda, message de la semaine, évolution, satisfaction)
  • /espace/connexion         lien de connexion par email (sans mot de passe)
  • /admin/demandes           demandes reçues (équipe)
"""
import os
import json
import secrets
import datetime
import smtplib
from email.message import EmailMessage
from flask import request, jsonify, session, redirect, url_for, abort, render_template_string, Response

import forge_data as FD

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEMO = os.environ.get("FORGE_DEMO", "1") == "1"   # en test : le lien de connexion s'affiche à l'écran
JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
AXES = [("sommeil", "Sommeil"), ("forme", "Forme"), ("recup", "Récupération"),
        ("stress", "Stress"), ("confort", "Confort"), ("nutrition", "Nutrition")]


# ----------------------------------------------------------------------
# Prix (recalculés côté serveur : le navigateur ne fixe jamais le prix)
# ----------------------------------------------------------------------
def price_items(kind, items):
    """items : [{key, freq, weeks}] → lignes détaillées + total."""
    disc = {"protocole": FD.REMISE["protocole"], "decouverte": FD.REMISE["decouverte"]}.get(kind)
    out, total, valeur = [], 0.0, 0.0
    for it in items:
        k = it.get("key")
        if k not in FD.PRESTATIONS:
            continue
        p = FD.PRESTATIONS[k]
        freq = max(1, min(3, int(it.get("freq", 1))))
        weeks = max(1, min(12, int(it.get("weeks", 1))))
        n = freq * weeks
        if p["kind"] == "ecole":
            weeks, n = p.get("seances", 5), p.get("seances", 5)
        if it.get("opt") and kind == "protocole":
            d = 0.0
            if p["kind"] != "ecole":
                weeks, n = 1, 1
        elif kind == "carte":
            if p["kind"] in ("consult", "test", "ecole", "abo"):
                d = 0.0
            elif p["kind"] == "mvt":
                weeks, n, d = FD.PROTOCOLE_SEMAINES, freq * FD.PROTOCOLE_SEMAINES, FD.REMISE["cycle"]
            else:
                d = FD.REMISE["cure"] if weeks > 1 else 0.0
        else:
            d = disc
        v = n * p["prix"]
        prix = round(v * (1 - d))
        out.append(dict(key=k, nom=p["nom"], freq=freq, weeks=weeks, seances=n, valeur=v, prix=prix,
                        option=bool(it.get("opt"))))
        total += prix
        valeur += v
    return out, round(total), round(valeur)


def protocole_items(besoin):
    return [dict(key=t[0], freq=t[1], weeks=t[2] if len(t) > 2 else FD.PROTOCOLE_SEMAINES)
            for t in FD.BESOINS[besoin]["protocole"]]


def catalog():
    return dict(prestations=FD.PRESTATIONS, besoins=FD.BESOINS, poles=FD.POLES, options=FD.OPTIONS_PROTOCOLE, cours=FD.COURS, horaires=FD.HORAIRES,
                froid=FD.FROID, force=FD.FORCE, remise=FD.REMISE,
                semaines=dict(protocole=FD.PROTOCOLE_SEMAINES, decouverte=FD.DECOUVERTE_SEMAINES))


# ----------------------------------------------------------------------
# Email (SMTP si configuré)
# ----------------------------------------------------------------------
def send_mail(to, subject, body):
    host = os.environ.get("SMTP_HOST")
    if not host:
        return False
    msg = EmailMessage()
    msg["From"] = os.environ.get("SMTP_FROM", "FORGE <no-reply@forge-saint-malo.fr>")
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", 587)), timeout=15) as s:
        s.starttls()
        if os.environ.get("SMTP_USER"):
            s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
        s.send_message(msg)
    return True


def register(app, get_db, IS_PG, login_required):
    id_col = "id SERIAL PRIMARY KEY" if IS_PG else "id INTEGER PRIMARY KEY AUTOINCREMENT"

    def init():
        c = get_db()
        c.execute(f"""CREATE TABLE IF NOT EXISTS users ({id_col}, email TEXT UNIQUE, prenom TEXT,
                     created_at TEXT, login_token TEXT, login_expires TEXT)""")
        c.execute(f"""CREATE TABLE IF NOT EXISTS orders ({id_col}, submission_id INTEGER, user_id INTEGER,
                     kind TEXT, besoin TEXT, items_json TEXT, dispo_json TEXT, plan_json TEXT,
                     total INTEGER, valeur INTEGER, start_date TEXT, status TEXT, created_at TEXT)""")
        c.execute(f"""CREATE TABLE IF NOT EXISTS satisfaction ({id_col}, user_id INTEGER, created_at TEXT,
                     score INTEGER, commentaire TEXT)""")
        c.commit()
        c.close()
    init()

    def fr(v):
        try:
            return datetime.date.fromisoformat(str(v)[:10]).strftime("%d/%m/%Y")
        except Exception:
            return v
    app.jinja_env.filters["fr"] = fr

    def now():
        return datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z"

    def one(sql, params=()):
        c = get_db()
        r = c.execute(sql, params).fetchone()
        c.close()
        return dict(r) if r else None

    def allrows(sql, params=()):
        c = get_db()
        r = [dict(x) for x in c.execute(sql, params).fetchall()]
        c.close()
        return r

    def sub_by_token(token):
        if not token or len(token) < 16:
            return None
        return one("SELECT * FROM submissions WHERE token = ?", (token,))

    def ensure_user(email, prenom):
        email = (email or "").strip().lower()
        if not email:
            return None
        u = one("SELECT * FROM users WHERE email = ?", (email,))
        if u:
            return u["id"]
        c = get_db()
        r = c.execute("INSERT INTO users (email, prenom, created_at) VALUES (?, ?, ?) RETURNING id",
                      (email, prenom, now())).fetchone()
        c.commit()
        c.close()
        return r["id"]

    app.config["FORGE_ENSURE_USER"] = ensure_user

    def next_monday():
        d = datetime.date.today()
        return d + datetime.timedelta(days=(7 - d.weekday()) % 7 or 7)

    # ------------------------------------------------------------------
    # Parcours solutions
    # ------------------------------------------------------------------
    @app.route("/solutions/<token>")
    def solutions(token):
        s = sub_by_token(token)
        if not s:
            abort(404)
        if s.get("user_id"):
            session["uid"] = s["user_id"]
        besoin = FD.OBJ2BESOIN.get(s.get("objectif") or "", "souffler")
        sec = []
        try:
            sec = [FD.OBJ2BESOIN[o] for o in json.loads(s.get("objectifs_sec") or "[]") if o in FD.OBJ2BESOIN]
        except Exception:
            pass
        sec = [b for b in dict.fromkeys(sec) if b != besoin][:1]
        ctx = dict(token=token, prenom=s.get("prenom") or "", besoin=besoin, secondaire=sec[0] if sec else None,
                   pointFort=s.get("meilleur_axe"), espace=bool(s.get("user_id")),
                   catalog=catalog(), start=next_monday().isoformat())
        with open(os.path.join(BASE_DIR, "solutions.html"), encoding="utf-8") as fh:
            html = fh.read()
        data = json.dumps(ctx, ensure_ascii=False).replace("</", "<\\/")
        return Response(html.replace("/*__FORGE_DATA__*/null", data), mimetype="text/html")

    @app.route("/api/order", methods=["POST"])
    def api_order():
        d = request.get_json(silent=True) or {}
        s = sub_by_token(d.get("token"))
        if not s:
            return jsonify(ok=False, error="bilan introuvable"), 404
        kind = d.get("kind")
        if kind not in ("protocole", "decouverte", "carte"):
            return jsonify(ok=False, error="type invalide"), 400
        besoin = FD.OBJ2BESOIN.get(s.get("objectif") or "", "souffler")
        if kind == "protocole":
            opts = [o for o in (d.get("options") or []) if o in FD.OPTIONS_PROTOCOLE]
            items = protocole_items(besoin) + [dict(key=o, freq=1, weeks=1, opt=True) for o in dict.fromkeys(opts)]
        else:
            items = d.get("items") or []
            if kind == "decouverte":
                allowed = FD.BESOINS[besoin]["decouverte"]
                items = [i for i in items if i.get("key") in allowed][:2]
        lines, total, valeur = price_items(kind, items)
        if not lines:
            return jsonify(ok=False, error="aucune prestation"), 400
        plan = d.get("plan") or []
        plan = [p for p in plan if isinstance(p, dict) and p.get("key") in FD.PRESTATIONS][:40]
        c = get_db()
        r = c.execute("""INSERT INTO orders (submission_id, user_id, kind, besoin, items_json, dispo_json, plan_json,
                         total, valeur, start_date, status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) RETURNING id""",
                      (s["id"], s.get("user_id"), kind, besoin, json.dumps(lines, ensure_ascii=False),
                       json.dumps(d.get("dispo") or {}, ensure_ascii=False)[:20000],
                       json.dumps(plan, ensure_ascii=False), total, valeur, next_monday().isoformat(),
                       "demande", now())).fetchone()
        c.commit()
        c.close()
        return jsonify(ok=True, id=r["id"], total=total, espace=bool(s.get("user_id")))

    # ------------------------------------------------------------------
    # Espace personnel
    # ------------------------------------------------------------------
    def current_user():
        uid = session.get("uid")
        return one("SELECT * FROM users WHERE id = ?", (uid,)) if uid else None

    @app.route("/espace/connexion", methods=["GET", "POST"])
    def espace_login():
        info = link = None
        if request.method == "POST":
            email = (request.form.get("email") or "").strip().lower()
            u = one("SELECT * FROM users WHERE email = ?", (email,))
            info = "Si un espace existe pour cette adresse, un lien de connexion vient d'être envoyé. Il est valable 30 minutes."
            if u:
                tok = secrets.token_urlsafe(24)
                exp = (datetime.datetime.utcnow() + datetime.timedelta(minutes=30)).isoformat()
                c = get_db()
                c.execute("UPDATE users SET login_token = ?, login_expires = ? WHERE id = ?", (tok, exp, u["id"]))
                c.commit()
                c.close()
                url = request.host_url.rstrip("/") + url_for("espace_token", tok=tok)
                sent = False
                try:
                    sent = send_mail(email, "Votre lien de connexion FORGE",
                                     f"Bonjour {u.get('prenom') or ''},\n\nVoici votre lien pour ouvrir votre espace FORGE "
                                     f"(valable 30 minutes) :\n{url}\n\nL'équipe FORGE")
                except Exception as e:
                    print("[FORGE] email non envoyé :", e)
                if not sent and DEMO:
                    link = url
        return render_template_string(LOGIN_HTML, css=CSS, info=info, link=link)

    @app.route("/espace/lien/<tok>")
    def espace_token(tok):
        u = one("SELECT * FROM users WHERE login_token = ?", (tok,))
        if not u or not u.get("login_expires") or u["login_expires"] < datetime.datetime.utcnow().isoformat():
            return redirect(url_for("espace_login"))
        c = get_db()
        c.execute("UPDATE users SET login_token = NULL WHERE id = ?", (u["id"],))
        c.commit()
        c.close()
        session["uid"] = u["id"]
        return redirect(url_for("espace"))

    @app.route("/espace/deconnexion")
    def espace_logout():
        session.pop("uid", None)
        return redirect(url_for("espace_login"))

    @app.route("/espace", methods=["GET"])
    def espace():
        u = current_user()
        if not u:
            return redirect(url_for("espace_login"))
        subs = allrows("SELECT * FROM submissions WHERE user_id = ? ORDER BY id", (u["id"],))
        orders = allrows("SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC", (u["id"],))
        sats = allrows("SELECT * FROM satisfaction WHERE user_id = ? ORDER BY id DESC", (u["id"],))
        last = subs[-1] if subs else {}
        besoin = FD.OBJ2BESOIN.get(last.get("objectif") or "", "souffler")
        order = orders[0] if orders else None
        # agenda : 14 prochains jours à partir du plan de la dernière demande
        agenda = []
        week_no = 1
        if order:
            start = datetime.date.fromisoformat(order["start_date"])
            lines = {l["key"]: l for l in json.loads(order["items_json"] or "[]")}
            plan = json.loads(order["plan_json"] or "[]")
            today = datetime.date.today()
            week_no = max(1, min(6, (today - start).days // 7 + 1))
            for off in range(0, 15):
                day = today + datetime.timedelta(days=off)
                w = (day - start).days // 7
                if w < 0:
                    continue
                for p in sorted(plan, key=lambda x: x.get("start", 0)):
                    l = lines.get(p["key"])
                    if p.get("day") == day.weekday() and l and w < l["weeks"]:
                        agenda.append(dict(date=day, jour=JOURS[day.weekday()], heure=fmt(p.get("start", 0)),
                                           nom=FD.PRESTATIONS[p["key"]]["nom"]))
            besoin = order["besoin"] or besoin
        message = FD.MESSAGES.get(besoin, FD.MESSAGES["souffler"])[week_no - 1]
        evo = [dict(date=fr(s["created_at"] or ""), global_=s.get("score_global"),
                    axes=[(lbl, s.get("s_" + k)) for k, lbl in AXES]) for s in subs]
        return render_template_string(ESPACE_HTML, css=CSS, u=u, agenda=agenda[:12], message=message,
                                      week_no=week_no, besoin=FD.BESOINS[besoin]["nom"], order=order,
                                      lines=json.loads(order["items_json"]) if order else [], evo=evo,
                                      sats=sats, axes=AXES, KIND=KIND)

    @app.route("/espace/satisfaction", methods=["POST"])
    def espace_sat():
        u = current_user()
        if not u:
            return redirect(url_for("espace_login"))
        try:
            score = max(1, min(5, int(request.form.get("score", 0))))
        except ValueError:
            return redirect(url_for("espace"))
        c = get_db()
        c.execute("INSERT INTO satisfaction (user_id, created_at, score, commentaire) VALUES (?,?,?,?)",
                  (u["id"], now(), score, (request.form.get("commentaire") or "")[:1000]))
        c.commit()
        c.close()
        return redirect(url_for("espace") + "#satisfaction")

    # ------------------------------------------------------------------
    # Équipe : demandes reçues
    # ------------------------------------------------------------------
    @app.route("/admin/demandes")
    @login_required
    def admin_orders():
        rows = allrows("""SELECT o.*, s.prenom, s.nom, s.email FROM orders o
                          LEFT JOIN submissions s ON s.id = o.submission_id ORDER BY o.id DESC LIMIT 300""")
        for r in rows:
            r["lines"] = json.loads(r["items_json"] or "[]")
        return render_template_string(ADMIN_HTML, css=CSS, rows=rows, KIND=KIND)


KIND = {"protocole": "Protocole 6 sem.", "decouverte": "Découverte", "carte": "À la carte"}


def fmt(m):
    m = int(m)
    return f"{m // 60}h{m % 60:02d}"


CSS = """
@font-face{font-family:Ranade;src:url("/static/fonts/ranade-regular.woff") format("woff");font-weight:400;font-display:swap}
:root{--bg:#EAEBD9;--paper:#F5F5EC;--ink:#191C15;--forest:#21241B;--subtle:#3D483A;--muted:#5F6358;--line:color-mix(in srgb,#191C15 18%,transparent);--acc:#FF8653;--acc-strong:#9C4418;--soft:#F7D9C8;--fh:Ranade,"Hanken Grotesk",sans-serif;--fl:Montserrat,sans-serif}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Inter,sans-serif}
h1,h2,h3{font-family:var(--fh);font-weight:400;margin:0;line-height:1.05;letter-spacing:-.01em}h1{font-size:clamp(30px,3.6vw,48px)}h2{font-size:24px;margin-bottom:14px}
.eyebrow{font:500 13px var(--fh);letter-spacing:.06em;text-transform:uppercase;color:var(--acc)}
.wrap{max-width:1100px;margin:0 auto;padding:24px max(4vw,16px) 60px}
.top{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:30px;flex-wrap:wrap}
.logo{display:inline-flex;color:var(--ink);text-decoration:none}.logo-svg{height:40px;width:auto;display:block}.logo span{display:none}
.muted{color:var(--muted)}.card{background:var(--paper);border:1px solid var(--line);border-radius:6px;padding:24px;margin-bottom:18px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}@media(max-width:760px){.grid{grid-template-columns:minmax(0,1fr)}}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:10px;min-height:52px;padding:0 22px;border-radius:4px;background:var(--acc);color:var(--ink);border:1px solid transparent;font:400 15px var(--fl);letter-spacing:.04em;text-decoration:none;cursor:pointer}
.btn.ghost{background:transparent;border-color:var(--ink)}
input,textarea,select{width:100%;min-height:48px;border:1px solid var(--line);border-radius:4px;background:#fff;font:16px Inter,sans-serif;padding:10px 12px;color:var(--ink)}
.msg{background:var(--forest);color:#EAEBD9;border-radius:6px;padding:24px}.msg .muted{color:#B9BCA6}
.ag{list-style:none;margin:0;padding:0}.ag li{display:grid;grid-template-columns:7.5em 4em minmax(0,1fr);gap:10px;padding:10px 0;border-bottom:1px solid var(--line)}
.ag b{white-space:nowrap;font-weight:600}.bar{display:grid;grid-template-columns:7em minmax(0,1fr) 3em;gap:10px;align-items:center;font-size:14px;margin:7px 0}
.track{height:8px;background:#DCDDC9;border-radius:2px;overflow:hidden}.fill{height:100%;background:var(--acc)}
.stars{display:flex;gap:8px;flex-wrap:wrap}.stars label{display:flex;align-items:center;gap:6px;border:1px solid var(--line);border-radius:4px;padding:8px 14px;cursor:pointer;background:#fff}
.stars input{width:auto;min-height:0}table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:9px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{font:500 11px var(--fh);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.note{background:var(--soft);border-radius:4px;padding:12px 14px;font-size:14px;margin-top:14px;overflow-wrap:anywhere}
"""

HEAD = """<!doctype html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<link href="https://fonts.googleapis.com/css2?family=Hanken+Grotesk:wght@400;500&family=Inter:wght@400;500;600&family=Montserrat:wght@400;600&display=swap" rel=stylesheet>
<title>Forge · Mon espace</title><style>{{css|safe}}</style></head><body><div class=wrap>
<div class=top><a class=logo href="/" aria-label="Forge, accueil"><svg class="logo-svg" viewBox="0 0 114 45" fill="currentColor" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Forge"><path d="M66.6683 18.3338L64.7315 18.3182H62.8014L60.8691 18.2801L58.9368 18.3674L57.0045 18.3562L55.0722 18.3204L53.1398 18.3294L51.2053 18.3226L49.273 18.3383L47.3362 18.3338V17.4254L49.273 17.4344L51.2053 17.3986L53.1376 17.4523L55.0699 17.3807L57.0022 17.4724L58.9346 17.3874L60.8669 17.4724L62.7992 17.4433L64.7315 17.4344L66.6593 17.4456L66.6683 18.3338Z"/><path d="M66.6593 0.930788L64.7315 0.935262L62.8014 0.959875L60.8691 0.973299L58.9368 0.959875L55.0722 0.92855L53.1398 0.941975L51.2053 0.948687L49.273 0.973299L47.3205 0.984487L47.3339 0.0402745L49.273 0.0648866L51.2053 0.0536993L53.1376 0.0648866L55.0699 0L57.0022 0.0894988L58.9346 0.0939737L60.8669 0.0648866L62.7992 0.107399L64.7315 0.00671241L66.6571 0.0693616L66.6593 0.930788Z"/><path d="M52.4323 4.55325L49.9917 4.12813L47.7862 3.8395L47.2959 3.86411L47.3854 2.9736L47.7862 2.9199L50.2358 3.26894L52.4323 3.66498L54.1049 3.46584L55.7058 2.95346L57.2642 2.49254L58.8808 2.30907L61.4692 2.62679L63.8381 2.87291L66.2205 2.98255L66.6168 2.97584L66.675 3.84621H66.2205L63.7777 3.71196L61.3415 3.48598L58.8808 3.29579L56.0215 3.83502L54.2661 4.38992L52.4323 4.55325Z"/><path d="M53.8451 7.62754L52.1479 8.54042L50.3567 8.65901L47.7862 9.63902L47.3675 9.62112L47.3272 8.73956L47.7862 8.75746L49.8036 7.99224L51.8457 7.71256L53.8451 6.80191L53.975 6.7952L54.031 6.73031L53.8451 6.65647L51.5994 6.7236L49.6917 6.76387L47.7862 6.7236L47.3115 6.75269L47.3854 5.87112L47.7862 5.80847L49.6872 5.7861L51.5904 5.85322L53.8451 5.83085L54.8079 6.30967L54.9401 7.18899L53.8451 7.62754Z"/><path d="M66.7064 14.4541L66.6325 15.3468L66.2205 15.4184L64.3621 15.3267L62.5059 15.4095L60.1123 15.4811L57.553 14.8635L55.7976 14.293L53.9504 14.2079L53.6033 14.199L52.4301 14.2818L51.015 14.8076L49.4319 15.2886L47.7862 15.4318L47.3026 15.4497V14.5212L47.7862 14.4966L50.6052 13.9797L52.2218 13.3801L53.5138 13.3443L53.9504 13.3331L54.0534 13.3241L55.97 13.4226L57.9023 14.02L60.1123 14.5078L62.4857 14.501L64.3531 14.4876L66.2205 14.4362L66.7064 14.4541Z"/><path d="M66.6482 12.494L64.7494 12.5097L62.8328 12.5701L60.9161 12.5544L58.9928 12.5455L58.9905 11.6192L61.037 11.6863L62.7343 10.5698L64.1561 9.06175L66.2205 8.76417L66.6504 8.75298L66.6325 9.61889L66.2205 9.60098L64.6464 9.90976L63.5135 10.9972L63.1462 11.6729L64.9084 11.608L66.6616 11.6505L66.6482 12.494Z"/><path d="M47.7862 12.5522L47.3071 12.5477L47.3003 11.6214L47.7862 11.5901L49.6312 11.4133L51.2926 10.5944L52.9115 9.81354L54.9669 9.23851L57.1075 9.16244L59.248 9.13335L60.166 9.1244L60.9139 8.96107L61.0639 8.56504L60.166 8.01014L60.128 7.96987L57.9091 7.89827L56.4358 6.48195L56.953 5.20883L58.489 4.60248L60.1571 4.77252L62.1096 5.20883L64.1292 5.75254L66.2205 5.82637L66.6459 5.8577L66.6884 6.74821L66.2205 6.70346L64.0038 6.59606L61.8431 6.08816L59.9869 5.59144L57.5687 5.8756L57.3426 6.37231L58.5718 7.05251L60.1638 7.07488L60.166 7.10844L61.7737 7.90051L61.7692 9.22733L60.166 10.006L59.2413 10.0686L57.2127 10.0418L55.1953 10.2006L53.1981 10.5497L51.7942 11.3731L49.9021 12.3374L47.7862 12.5522Z"/><path d="M0 44.7002V27.0555H11.9902V28.8231H3.80642V35.0835H11.2424V36.822H3.80642V44.7002H0Z"/><path d="M21.5824 35.8913C21.5824 29.6599 24.5201 26.7557 30.008 26.7557C35.496 26.7557 38.3709 29.6621 38.3709 35.8913C38.3709 42.1204 35.4624 44.9978 30.008 44.9978C24.5536 44.9978 21.5824 42.0622 21.5824 35.8913ZM34.3832 35.8913C34.3832 30.4676 32.883 28.5501 30.0058 28.5501C27.1286 28.5501 25.5993 30.4676 25.5993 35.8913C25.5993 41.3149 27.1577 43.2324 30.0058 43.2324C32.8539 43.2324 34.3832 41.2545 34.3832 35.8913Z"/><path d="M49.0715 44.7002V27.0555H56.4156C60.4325 27.0555 63.4306 28.6441 63.4306 32.1189C63.4306 34.6651 61.8118 36.162 59.3533 36.793C60.8534 37.3613 61.6326 38.2607 62.17 39.7889L63.9098 44.7024H59.5928L57.7926 39.4287C57.1635 37.6007 56.5634 37.1219 54.7341 37.1219H52.8756V44.7002H49.0692H49.0715ZM52.8779 35.3811H55.7573C58.0949 35.3811 59.3846 34.2132 59.3846 32.1166C59.3846 30.0201 58.0949 28.8231 55.7573 28.8231H52.8779V35.3834V35.3811Z"/><path d="M74.2498 35.8913C74.2498 28.5814 79.3773 26.7557 83.2128 26.7557C88.0693 26.7557 90.8279 28.8835 90.8279 31.6378C90.8279 31.8772 90.7965 32.148 90.7674 32.3851H86.6587C86.6901 32.1457 86.7192 31.9063 86.7192 31.696C86.7192 29.5995 85.219 28.4315 83.2106 28.4315C80.3625 28.4315 78.2644 30.7093 78.2644 35.8308C78.2644 40.9524 80.3625 43.0221 83.1792 43.0221C85.7586 43.0221 86.8961 41.2545 86.8961 38.6187V37.6902H83.8979V35.9226H90.7047V44.7002H88.7254L87.3775 42.7513C86.3296 44.2504 84.6503 45 82.6418 45C79.0459 45 74.2476 43.2011 74.2476 35.8935L74.2498 35.8913Z"/><path d="M101.978 44.7002V27.0555H114V28.8231H105.785V34.9336H113.339V36.7303H105.785V42.9326H114V44.7002H101.978Z"/></svg></a>{% block nav %}{% endblock %}</div>"""

LOGIN_HTML = HEAD.replace("{% block nav %}{% endblock %}", "") + """
<div class=card style="max-width:480px;margin:6vh auto">
<h1>Mon espace</h1><p class=muted style="margin:8px 0 18px">Entrez l'email utilisé pour votre bilan : on vous envoie un lien de connexion, sans mot de passe.</p>
<form method=post><input type=email name=email required placeholder="vous@exemple.fr" autocomplete=email>
<button class=btn style="margin-top:12px;width:100%">Recevoir mon lien</button></form>
{% if info %}<p class=note>{{info}}</p>{% endif %}
{% if link %}<p class=note><b>Mode test</b> (aucun email configuré) : <a href="{{link}}">ouvrir mon espace</a></p>{% endif %}
</div></div></body></html>"""

ESPACE_HTML = HEAD.replace("{% block nav %}{% endblock %}", '<a class="btn ghost" href="/espace/deconnexion">Se déconnecter</a>') + """
<p class=eyebrow>Mon espace Forge</p><h1 style="margin-top:10px">Bonjour {{u.prenom or ''}}</h1><p class=muted style="margin:6px 0 22px">{{besoin}}{% if order %} · {{KIND[order.kind]}} · semaine {{week_no}}{% endif %}</p>
<div class=msg style="margin-bottom:18px"><p class=muted style="font-size:14px;margin:0 0 6px">Le message de la semaine</p><p style="margin:0;font-size:17px">{{message}}</p></div>
<div class=grid>
 <div class=card><h2>Mon agenda</h2>
 {% if agenda %}<ul class=ag>{% for a in agenda %}<li><span>{{a.jour}} {{a.date.strftime('%d/%m')}}</span><b>{{a.heure}}</b><span>{{a.nom}}</span></li>{% endfor %}</ul>
 {% elif order %}<p class=muted>Votre programme commence le {{order.start_date|fr}}. Vos rendez-vous s'afficheront ici.</p>
 {% else %}<p class=muted>Pas encore de programme. Choisissez une solution depuis votre bilan.</p>{% endif %}
 {% if order %}<p class=note>Demande du {{order.created_at|fr}} · {{order.total}} € · {{ 'en attente de paiement' if order.status=='demande' else order.status }}</p>{% endif %}
 </div>
 <div class=card><h2>Mon évolution</h2>
 {% if evo %}{% set first = evo[0] %}{% set lastb = evo[-1] %}
  <p class=muted style="margin-bottom:8px">{{evo|length}} bilan{{'s' if evo|length>1}} · dernier le {{lastb.date}}{% if evo|length>1 %} · comparé au premier ({{first.date}}){% endif %}</p>
  {% for i in range(lastb.axes|length) %}{% set lbl, v = lastb.axes[i] %}{% set v0 = first.axes[i][1] %}
  <div class=bar><span>{{lbl}}</span><div class=track><div class=fill style="width:{{(v or 0)|round|int}}%"></div></div><b>{{(v or 0)|round|int}}{% if evo|length>1 and v is not none and v0 is not none %}<small class=muted> {{'%+d'|format(((v-v0))|round|int)}}</small>{% endif %}</b></div>{% endfor %}
 {% endif %}<a class="btn ghost" style="margin-top:14px" href="/">Refaire mon bilan</a></div>
</div>
<div class=card id=satisfaction><h2>Comment ça se passe ?</h2>
<form method=post action="/espace/satisfaction"><div class=stars>{% for i in range(1,6) %}<label><input type=radio name=score value={{i}} required> {{i}}</label>{% endfor %}</div>
<textarea name=commentaire rows=3 style="margin-top:12px" placeholder="Un mot pour l'équipe (facultatif)"></textarea>
<button class=btn style="margin-top:12px">Envoyer</button></form>
{% if sats %}<table style="margin-top:16px"><tr><th>Date</th><th>Note</th><th>Commentaire</th></tr>{% for s in sats %}<tr><td>{{s.created_at|fr}}</td><td>{{s.score}}/5</td><td>{{s.commentaire}}</td></tr>{% endfor %}</table>{% endif %}
</div>
<p class=muted style="font-size:13px">Bilan de bien-être : ne remplace pas un avis médical.</p>
</div></body></html>"""

ADMIN_HTML = HEAD.replace("{% block nav %}{% endblock %}", '<a class="btn ghost" href="/admin">← Bilans</a>') + """
<h1>Demandes reçues</h1><p class=muted style="margin:6px 0 18px">Devis envoyés depuis le parcours Solutions (pas de paiement en mode test).</p>
<div class=card style="overflow-x:auto"><table><tr><th>Date</th><th>Personne</th><th>Type</th><th>Prestations</th><th>Total</th><th>Statut</th></tr>
{% for r in rows %}<tr><td>{{r.created_at[:16].replace('T',' ')}}</td><td>{{r.prenom}} {{r.nom}}<br><span class=muted>{{r.email}}</span></td>
<td>{{KIND.get(r.kind, r.kind)}}</td><td>{% for l in r.lines %}{{l.nom}} : {{l.seances}} séance{{'s' if l.seances>1}}<br>{% endfor %}</td>
<td><b>{{r.total}} €</b></td><td>{{r.status}}</td></tr>{% else %}<tr><td colspan=6 class=muted>Aucune demande pour l'instant.</td></tr>{% endfor %}
</table></div></div></body></html>"""
