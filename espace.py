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
        if kind == "carte":
            if p["kind"] == "mvt":
                weeks, n, d = FD.PROTOCOLE_SEMAINES, freq * FD.PROTOCOLE_SEMAINES, FD.REMISE["cycle"]
            else:
                d = FD.REMISE["cure"] if weeks > 1 else 0.0
        else:
            d = disc
        v = n * p["prix"]
        prix = round(v * (1 - d))
        out.append(dict(key=k, nom=p["nom"], freq=freq, weeks=weeks, seances=n, valeur=v, prix=prix))
        total += prix
        valeur += v
    return out, round(total), round(valeur)


def protocole_items(besoin):
    return [dict(key=t[0], freq=t[1], weeks=t[2] if len(t) > 2 else FD.PROTOCOLE_SEMAINES)
            for t in FD.BESOINS[besoin]["protocole"]]


def catalog():
    return dict(prestations=FD.PRESTATIONS, besoins=FD.BESOINS, cours=FD.COURS, horaires=FD.HORAIRES,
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
            items = protocole_items(besoin)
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
.logo{font:400 22px var(--fh);letter-spacing:.32em;text-decoration:none;color:var(--ink)}.logo span{display:none}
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
<div class=top><a class=logo href="/">FORGE</a>{% block nav %}{% endblock %}</div>"""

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
