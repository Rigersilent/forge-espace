# FORGE · Espace

Version de test du parcours complet, à côté de `forge-bilan` (qui reste en production sur Scalingo) :

**questionnaire → solutions FORGE → disponibilités → proposition (agenda + devis + « Acheter ») → espace personnel**

## Le parcours

| Étape | Adresse | Ce qui se passe |
|---|---|---|
| Questionnaire | `/` | Le bilan. Nouvelle case : « Je crée mon espace personnel FORGE ». À la fin, bouton **Découvrir les solutions FORGE**. |
| Solutions | `/solutions/<jeton>` | 3 choix : **le protocole** (6 semaines, mis en avant, sans choix possible), **la découverte** (1 ou 2 prestations parmi 4, en séance seule ou à la fréquence idéale sur 3 semaines), **à la carte** (machines à la séance ou en cure ; small groups uniquement en cycle de 6 semaines). |
| Disponibilités | même page | Semainier façon Doctolib : on glisse sur les plages libres. Raccourcis midis / soirs / samedi matin. |
| Proposition | même page | Semaine type calée sur les cours et les horaires FORGE, devis détaillé, bouton **Acheter**. En test, la demande est enregistrée sans paiement. |
| Espace personnel | `/espace` | Agenda des 2 prochaines semaines, message de la semaine, évolution des bilans, note de satisfaction. Connexion par lien envoyé par email (`/espace/connexion`). |
| Équipe | `/admin`, `/admin/demandes` | Bilans (comme avant) et demandes / devis reçus. |

## Où modifier quoi

Tout le contenu métier est dans **`forge_data.py`** : prestations, prix (hypothèses), fréquences idéales et sources, 4 choix de découverte par besoin, protocoles, remises, horaires, planning des cours, messages hebdomadaires. Le PDF `docs/FORGE_frequences_ideales.pdf` se régénère depuis ce fichier :

```bash
python3 docs/build_pdf.py
```

Règles de planification (dans `solutions.html`) : les cours se placent sur des jours les plus espacés possible ; une machine se place de préférence juste après le cours du même jour ; jamais de bain froid ni de contraste le même jour qu'une séance de force (Reformer, réathlétisation).

## Lancer en local

```bash
pip install -r requirements.txt
FORGE_ADMIN_PASSWORD=test python3 app.py   # http://127.0.0.1:8000
```

## Variables d'environnement

| Variable | Rôle |
|---|---|
| `FORGE_ADMIN_PASSWORD`, `FORGE_SECRET_KEY` | Accès équipe et sessions (obligatoires en ligne). |
| `DATABASE_URL` | Base Postgres (Neon en test, voir `NEON.md`). Sans elle : SQLite locale. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Envoi du lien de connexion à l'espace personnel. |
| `FORGE_DEMO` | `1` par défaut : sans SMTP, le lien de connexion s'affiche à l'écran. **Mettre `0` dès que de vraies personnes l'utilisent.** |
| `FORGE_HTTPS` | `1` en ligne (cookies sécurisés). |

## Données de santé

L'espace personnel conserve des données de bien-être et de santé. Cette version sert aux essais avec **des comptes fictifs uniquement** (Render et Neon ne sont pas des hébergeurs HDS). La version réelle doit tourner chez un hébergeur certifié HDS, comme Scalingo pour `forge-bilan`.
