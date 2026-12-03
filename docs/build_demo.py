"""Construit docs/demo.html : simulation autonome du parcours Solutions après un bilan fictif.
Pas de serveur : le bouton « Acheter » est simulé. Profil modifiable via la barre du haut (#souffler, #accompagner…)."""
import json, os, sys, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import forge_data as FD
from espace import catalog

d = datetime.date.today()
start = d + datetime.timedelta(days=(7 - d.weekday()) % 7 or 7)
PROFILS = {  # bilans fictifs
    "souffler":    dict(prenom="Léa", secondaire="accompagner"),
    "recuperer":   dict(prenom="Hugo", secondaire="renforcer"),
    "accompagner": dict(prenom="Camille", secondaire="souffler"),
    "renforcer":   dict(prenom="Sarah", secondaire="longevite"),
    "longevite":   dict(prenom="Michel", secondaire="renforcer"),
}
data = dict(token="demo-simulation-forge", prenom="Camille", besoin="accompagner", secondaire="souffler",
            espace=True, catalog=catalog(), start=start.isoformat(), demo=True, profils=PROFILS)

html = open(os.path.join(ROOT, "solutions.html"), encoding="utf-8").read()
js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
# profil choisi par le hash, avant que le script ne lise D
html = html.replace("const D=/*__FORGE_DATA__*/null;",
    "const D=" + js + ";{const h=location.hash.slice(1);if(D.profils[h]){D.besoin=h;D.prenom=D.profils[h].prenom;D.secondaire=D.profils[h].secondaire}}")
# achat simulé (pas de serveur dans la démo)
html = html.replace("""  try{const r=await fetch("/api/order",""", """  if(D.demo){await new Promise(r=>setTimeout(r,500));
    $("buyBox").innerHTML=`<div class="ok"><b>Simulation : c'est noté !</b><p style="margin-top:6px">Dans la vraie version, la demande arrive dans l'admin FORGE (Demandes) et la personne retrouve son agenda dans son espace personnel.</p></div>`;return}
  try{const r=await fetch("/api/order",""")
# barre de simulation
bar = """<div style="background:#21241B;color:#EAEBD9;font-size:14px;padding:10px max(4vw,16px);display:flex;gap:10px;align-items:center;flex-wrap:wrap">
<b style="font:500 12px Ranade,'Hanken Grotesk',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:#FF8653">Simulation</b><span style="opacity:.8">Bilan fictif déjà rempli. Changer de profil :</span>
<select id="demoP" aria-label="Profil" style="min-height:38px">__OPTS__</select></div>"""
opts = "".join(f'<option value="{k}">{v["prenom"]} · {FD.BESOINS[k]["nom"]}</option>' for k, v in PROFILS.items())
html = html.replace('<body>\n<div class="wrap">', "<body>\n" + bar.replace("__OPTS__", opts) + '\n<div class="wrap">', 1)
html = html.replace("render();\n}\n</script>", """render();
const dp=document.getElementById("demoP");dp.value=D.besoin;
dp.addEventListener("change",()=>{const k=dp.value;D.besoin=k;D.prenom=D.profils[k].prenom;D.secondaire=D.profils[k].secondaire;B=C.besoins[k];S.dec={keys:[],mode:"ideale"};S.carte={};S.showCarte=false;S.kind=null;try{history.replaceState(null,"","#"+k)}catch(e){}go(1)});
}
</script>""")
html = html.replace('<a class="logo" href="/">', '<a class="logo" href="#">')
html = html.replace("const C=D.catalog,P=C.prestations,B=C.besoins[D.besoin];", "const C=D.catalog,P=C.prestations;let B=C.besoins[D.besoin];")
out = os.path.join(ROOT, "docs", "demo.html")
open(out, "w", encoding="utf-8").write(html)
print(out)
