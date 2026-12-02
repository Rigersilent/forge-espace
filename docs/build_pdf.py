import sys
sys.path.insert(0, "/home/claude/forge-espace")
from forge_data import PRESTATIONS as P, BESOINS as B, PROTOCOLE_SEMAINES, DECOUVERTE_SEMAINES
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph, Table,
                                TableStyle, Spacer, PageBreak, KeepTogether)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

F = "/usr/share/fonts/truetype/liberation/"
pdfmetrics.registerFont(TTFont("A", F + "LiberationSans-Regular.ttf"))
pdfmetrics.registerFont(TTFont("AB", F + "LiberationSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("AI", F + "LiberationSans-Italic.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("A", normal="A", bold="AB", italic="AI", boldItalic="AB")

INK = colors.HexColor("#1C1A17"); ACC = colors.HexColor("#C85A1A"); ACC2 = colors.HexColor("#E8743B")
CREAM = colors.HexColor("#FBF6EE"); SAND = colors.HexColor("#E7DBCB"); SOFT = colors.HexColor("#F6DCC9")
MUTED = colors.HexColor("#6F6456"); LINE = colors.HexColor("#D8CBB8")
MVT = colors.HexColor("#2F4858"); MAC = ACC2
PREUVE = {"Forte": colors.HexColor("#2E7D4F"), "Modérée": colors.HexColor("#B8860B"),
          "Faible à modérée": colors.HexColor("#C8641F"), "Faible": colors.HexColor("#A33B2B")}

st = lambda n, **k: ParagraphStyle(n, fontName=k.pop("f", "A"), fontSize=k.pop("s", 10), leading=k.pop("l", 13.5),
                                   textColor=k.pop("c", INK), **k)
H1 = st("h1", f="AB", s=24, l=28); H2 = st("h2", f="AB", s=16, l=20, c=ACC, spaceBefore=4, spaceAfter=6)
BODY = st("b", s=10.5, l=15); SMALL = st("sm", s=9, l=12, c=MUTED)
CELL = st("c", s=8.8, l=11.4); CELLB = st("cb", f="AB", s=9.5, l=12.5); HEAD = st("h", f="AB", s=9, l=11, c=colors.white)
CELLW = st("cw", f="AB", s=9.5, l=12, c=colors.white)
Pp = Paragraph

def page(c, d):
    w, h = landscape(A4)
    c.setFillColor(CREAM); c.rect(0, 0, w, h, fill=1, stroke=0)
    c.setFillColor(INK); c.rect(0, h - 14 * mm, w, 14 * mm, fill=1, stroke=0)
    c.setFillColor(ACC2); c.rect(0, h - 15 * mm, w, 1 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white); c.setFont("AB", 14); c.drawString(14 * mm, h - 9.5 * mm, "FORGE")
    c.setFont("A", 9.5); c.setFillColor(colors.HexColor("#D8C9BE"))
    c.drawString(34 * mm, h - 9.5 * mm, "Fréquences idéales · découvertes · protocoles")
    c.setFillColor(MUTED); c.setFont("A", 8)
    c.drawRightString(w - 14 * mm, 8 * mm, f"Document de travail · décembre 2026 · page {d.page}")

def tstyle(extra=()):
    return TableStyle([("BACKGROUND", (0, 0), (-1, 0), INK), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                       ("LINEBELOW", (0, 1), (-1, -1), 0.5, LINE), ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                       ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5), ("LEFTPADDING", (0, 0), (-1, -1), 6),
                       ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("BACKGROUND", (0, 1), (-1, -1), colors.white)] + list(extra))

def chip(key):
    p = P[key]; col = MVT if p["kind"] == "mvt" else MAC
    return Pp(f'<font color="{col.hexval().replace("0x", "#")}"><b>{p["nom"]}</b></font><br/>'
              f'<font size="8.5" color="#6F6456">{p["freq_txt"]}</font>', CELL)

story = []
W = landscape(A4)[0] - 28 * mm

# ---------- Page 1 : principe + fréquences ----------
story += [Pp("Quelle fréquence pour chaque prestation ?", H1), Spacer(1, 6),
          Pp("La fréquence idéale, c'est <b>celle qu'utilisent les études qui montrent un effet</b>. "
             "C'est elle qu'on propose dans la Découverte « fréquence idéale », dans les protocoles de "
             f"{PROTOCOLE_SEMAINES} semaines et dans les cures à la carte. "
             "La colonne « Preuve » dit à quel point on peut s'y fier.", BODY), Spacer(1, 5)]
rows = [[Pp(x, HEAD) for x in ["Prestation", "Fréquence idéale", "Durée", "Ce que dit la science", "Preuve"]]]
groups = [("Mouvement · small groups", [k for k, v in P.items() if v["kind"] == "mvt"], MVT),
          ("Machines et bains", [k for k, v in P.items() if v["kind"] == "machine"], MAC)]
extra = []
for title, keys, col in groups:
    extra += [("BACKGROUND", (0, len(rows)), (-1, len(rows)), col), ("SPAN", (0, len(rows)), (-1, len(rows)))]
    rows.append([Pp(title, CELLW), "", "", "", ""])
    for k in keys:
        v = P[k]
        rows.append([Pp(v["nom"].replace("Photobiomodulation", "Photobio-<br/>modulation"), CELLB), Pp(f'<b>{v["freq_txt"]}</b>', CELL), Pp(v["duree"], CELL),
                     Pp(v["science"], CELL),
                     Pp(f'<font color="{PREUVE[v["preuve"]].hexval().replace("0x", "#")}"><b>{v["preuve"]}</b></font>', CELL)])
t = Table(rows, colWidths=[36 * mm, 32 * mm, 18 * mm, W - 114 * mm, 28 * mm], repeatRows=1)
t.setStyle(tstyle(extra)); story += [t, PageBreak()]

# ---------- Page 2 : découverte ----------
story += [Pp("La Découverte : 4 choix par besoin", H1), Spacer(1, 6),
          Pp("Pour chaque besoin, on propose <b>2 activités en mouvement</b> et <b>2 machines ou bains</b>, "
             "choisis parce qu'ils répondent à ce besoin. La personne en garde <b>1 ou 2</b>, puis choisit :", BODY),
          Spacer(1, 4),
          Pp(f"• <b>Séance seule</b> : une séance de chaque choix, pour essayer.<br/>"
             f"• <b>Fréquence idéale</b> : chaque choix à sa fréquence idéale pendant {DECOUVERTE_SEMAINES} semaines, "
             "assez pour sentir un premier effet sans s'engager sur 6 semaines.", BODY), Spacer(1, 10)]
rows = [[Pp(x, HEAD) for x in ["Besoin", "Mouvement 1", "Mouvement 2", "Machine / bain 1", "Machine / bain 2",
                                f"Exemple « fréquence idéale »"]]]
for b in B.values():
    d = b["decouverte"]; ex = [d[0], d[2]]
    n = sum(P[k]["freq"] for k in ex) * DECOUVERTE_SEMAINES
    rows.append([Pp(b["nom"], CELLB)] + [chip(k) for k in d] +
                [Pp(f'{P[ex[0]]["nom"]} + {P[ex[1]]["nom"]} : <b>{n} séances</b> en {DECOUVERTE_SEMAINES} semaines', CELL)])
t = Table(rows, colWidths=[44 * mm] + [40 * mm] * 4 + [W - 204 * mm], repeatRows=1)
t.setStyle(tstyle()); story += [t, Spacer(1, 8),
    Pp('<font color="#2F4858"><b>Bleu</b></font> = mouvement · <font color="#E8743B"><b>orange</b></font> = machine ou bain. '
       "Pourquoi ces choix : ce sont les prestations dont la science parle pour ce besoin (page 1). "
       "Pas de bain froid ni de contraste pour Renforcer : le froid freine les gains de muscle.", SMALL), PageBreak()]

# ---------- Page 3 : protocoles ----------
story += [Pp(f"Le protocole : une ordonnance de {PROTOCOLE_SEMAINES} semaines", H1), Spacer(1, 6),
          Pp("Le bilan donne la priorité principale, et <b>un seul protocole</b> en découle. On ne choisit pas : "
             "c'est la combinaison mouvement + régénération la plus utile pour ce besoin, à la fréquence des études. "
             "La priorité secondaire ajoute une option, si la personne le souhaite.", BODY), Spacer(1, 10)]
rows = [[Pp(x, HEAD) for x in ["Besoin", "Priorités du questionnaire", "Chaque semaine", "Visites / sem.",
                                f"Séances sur {PROTOCOLE_SEMAINES} sem.", "À savoir"]]]
LBL = {"souffler": "Souffler", "energie": "Énergie et sommeil", "recup_sport": "Récupération sportive",
       "douleur": "Douleurs", "rehab": "Retour de blessure", "force": "Force et forme", "longevite": "Vitalité"}
for b in B.values():
    prot = [(t[0], t[1], t[2] if len(t) > 2 else PROTOCOLE_SEMAINES) for t in b["protocole"]]
    lines = "<br/>".join(f'<b>{f}×</b> {P[k]["nom"]}' + (f" ({w} sem.)" if w != PROTOCOLE_SEMAINES else "") for k, f, w in prot)
    tot = sum(f * w for _, f, w in prot)
    mv = max([f for k, f, _ in prot if P[k]["kind"] == "mvt"] or [0])
    mc = sum(f for k, f, _ in prot if P[k]["kind"] == "machine")
    visits = f"{max(mv, mc)} à {mv + mc}" if mv and mc and max(mv, mc) != mv + mc else str(mv + mc)
    rows.append([Pp(b["nom"], CELLB), Pp(", ".join(LBL[o] for o in b["objectifs"]), CELL), Pp(lines, CELL),
                 Pp(visits, CELL), Pp(f"<b>{tot}</b>", CELL), Pp(b["note"], CELL)])
t = Table(rows, colWidths=[44 * mm, 36 * mm, 50 * mm, 22 * mm, 26 * mm, W - 178 * mm], repeatRows=1)
t.setStyle(tstyle()); story += [t, Spacer(1, 8),
    Pp("Visites par semaine : le chiffre le plus bas suppose que mouvement et machine se font le même jour, "
       "l'un après l'autre.", SMALL), Spacer(1, 14)]

# ---------- À la carte ----------
box = [Pp("Et à la carte ?", H2),
       Pp("Tout le catalogue est disponible. Les machines et les bains se prennent <b>à la séance</b> ou en <b>cure</b> "
          "(à la fréquence idéale, sur la durée choisie). Les small groups, le yoga et le Pilates se prennent "
          f"<b>uniquement en cycle de {PROTOCOLE_SEMAINES} semaines</b> : un groupe avance ensemble, et c'est la durée minimale "
          "pour qu'un effet apparaisse dans les études.", BODY),
       Spacer(1, 6),
       Pp("Horaires pris en compte pour les créneaux : 8h30–20h du lundi au mercredi, 8h30–21h du jeudi au samedi, "
          "dimanche matin machines seulement (pas de small group).", SMALL)]
bt = Table([[box]], colWidths=[W]); bt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SOFT),
    ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
    ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 12)]))
story.append(KeepTogether(bt))

out = "/home/claude/forge-espace/docs/FORGE_frequences_ideales.pdf"
doc = BaseDocTemplate(out, pagesize=landscape(A4), leftMargin=14 * mm, rightMargin=14 * mm,
                      topMargin=20 * mm, bottomMargin=14 * mm, title="FORGE · Fréquences idéales", author="FORGE")
doc.addPageTemplates([PageTemplate(frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")], onPage=page)])
doc.build(story)
print(out)
