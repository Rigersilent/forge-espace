"""Référentiel FORGE : prestations, fréquences idéales, découvertes et protocoles.
Source unique pour le PDF et pour l'application. Prix = hypothèses à valider."""

# kind : "mvt" (small group, cycle de 6 semaines obligatoire à la carte) ou "machine"
PRESTATIONS = {
    "pilates_tapis":  dict(minutes=50, nom="Pilates tapis", kind="mvt", duree="50 min", prix=20, freq=2,
        freq_txt="2× / semaine",
        science="Le Pilates fait partie des exercices les plus efficaces contre la lombalgie chronique ; l'effet optimal sur la douleur est obtenu à 2–3 séances par semaine sur 8 à 12 semaines (Fernández-Rodríguez 2022 ; Guo 2025).",
        preuve="Forte"),
    "pilates_reformer": dict(minutes=50, nom="Pilates Reformer", kind="mvt", duree="50 min", prix=32, freq=2,
        freq_txt="2× / semaine",
        science="Travail contre résistance : on suit le repère du renforcement, au moins 2 jours par semaine avec 48 h entre deux séances (OMS 2020 ; ACSM).",
        preuve="Forte"),
    "reathle": dict(minutes=60, nom="Réathlétisation", kind="mvt", duree="60 min", prix=30, freq=2,
        freq_txt="2× / semaine",
        science="Renforcement progressif, 2 à 3 jours par semaine avec 48 h de récupération entre deux séances (ACSM). On avance par critères, pas par dates.",
        preuve="Forte"),
    "mobilite": dict(minutes=50, nom="Mobilité", kind="mvt", duree="50 min", prix=20, freq=2,
        freq_txt="2× / semaine",
        science="La souplesse se travaille au moins 2 à 3 fois par semaine ; tous les jours, c'est encore mieux (ACSM).",
        preuve="Modérée"),
    "yoga": dict(minutes=60, nom="Yoga", kind="mvt", duree="60 min", prix=18, freq=2,
        freq_txt="1 à 2× / semaine",
        science="Les études font en moyenne 1,6 séance par semaine. Plus on pratique de séances par semaine, plus l'effet sur l'humeur est grand ; la durée de la séance compte moins (Brinsley 2021).",
        preuve="Modérée"),
    "sauna": dict(minutes=30, nom="Sauna", kind="machine", duree="20 min", prix=20, freq=2,
        freq_txt="2 à 3× / semaine",
        science="Un sauna fréquent est associé à moins de décès cardiovasculaires (Laukkanen 2015, étude d'observation). Pour le sommeil : chaleur passive 1 à 2 h avant le coucher (Haghayegh 2019).",
        preuve="Modérée"),
    "bain_froid": dict(minutes=30, nom="Bain froid", kind="machine", duree="11–15 min", prix=20, freq=1,
        freq_txt="1 à 2× / semaine",
        science="Meilleur effet sur les courbatures entre 11 et 15 °C pendant 11 à 15 min (Machado 2016). Jamais juste après une séance de renforcement : il freine les gains de muscle (Roberts 2015).",
        preuve="Modérée"),
    "contraste": dict(minutes=30, nom="Contraste chaud-froid", kind="machine", duree="30 min", prix=30, freq=2,
        freq_txt="1 à 2× / semaine",
        science="Le contraste réduit les courbatures et la fatigue perçue après l'effort (Bieuzen 2013). On finit par le chaud le soir.",
        preuve="Modérée"),
    "pbm": dict(minutes=30, nom="Photobiomodulation", kind="machine", duree="15–20 min", prix=35, freq=2,
        freq_txt="2 à 3× / semaine, en cure de 3 à 4 semaines",
        science="Les essais sur la douleur utilisent 2 à 3 séances par semaine pendant 3 à 4 semaines : une seule séance ne suffit pas. L'effet existe, mais avec une certitude faible, et surtout avec des appareils ciblés (Morgan 2024).",
        preuve="Faible à modérée"),
    "presso": dict(minutes=30, nom="Pressothérapie", kind="machine", duree="20–30 min", prix=25, freq=1,
        freq_txt="1 à 2× / semaine, après les grosses séances",
        science="Bénéfice faible à modéré, surtout sur les courbatures ressenties ; les protocoles les plus utilisés durent 20 à 30 min (Maia 2024).",
        preuve="Faible"),
    "neurorelax": dict(minutes=30, nom="Neurorelax", kind="machine", duree="30 min", prix=30, freq=2,
        freq_txt="1 à 2× / semaine",
        science="Pas d'étude sur l'appareil lui-même. Il repose sur la respiration lente (environ 6 cycles par minute), qui augmente la variabilité cardiaque et favorise le calme.",
        preuve="Faible"),
}

# 5 besoins de l'arbre ; clés du questionnaire (champ « objectif ») rattachées à chacun
BESOINS = {
    "souffler":    dict(nom="Souffler · stress et sommeil", objectifs=["souffler", "energie"],
        decouverte=["yoga", "pilates_tapis", "neurorelax", "sauna"],
        protocole=[("yoga", 1), ("neurorelax", 2), ("sauna", 1)],
        note="Sauna le soir, 1 à 2 h avant le coucher."),
    "recuperer":   dict(nom="Récupérer · sportifs", objectifs=["recup_sport"],
        decouverte=["mobilite", "pilates_reformer", "contraste", "pbm"],
        protocole=[("mobilite", 1), ("contraste", 2)],
        note="Pas de bain froid juste après une séance de musculation."),
    "accompagner": dict(nom="Accompagner · douleur et rehab", objectifs=["douleur", "rehab"],
        decouverte=["pilates_tapis", "reathle", "pbm", "sauna"],
        protocole=[("pilates_tapis", 2), ("pbm", 2, 4), ("sauna", 1)],
        note="PBM pendant les 4 premières semaines, le même jour que le Pilates. Réathlétisation à la place du Pilates en cas de blessure."),
    "renforcer":   dict(nom="Renforcer · force et forme", objectifs=["force"],
        decouverte=["pilates_reformer", "reathle", "sauna", "presso"],
        protocole=[("pilates_reformer", 2), ("sauna", 1)],
        note="Pas de froid dans ce protocole."),
    "longevite":   dict(nom="Longévité · vitalité", objectifs=["longevite"],
        decouverte=["pilates_reformer", "mobilite", "sauna", "contraste"],
        protocole=[("pilates_reformer", 2), ("sauna", 2)],
        note="Test VO2 et seuils conseillé au départ et à 12 semaines."),
}
OBJ2BESOIN = {o: b for b, d in BESOINS.items() for o in d["objectifs"]}

PROTOCOLE_SEMAINES = 6
DECOUVERTE_SEMAINES = 3
REMISE = dict(protocole=0.20, cycle=0.15, cure=0.10, decouverte=0.10)  # hypothèses

# Horaires : 0 = lundi … 6 = dimanche. Dimanche matin : machines seulement.
HORAIRES = {0: ("08:30", "20:00"), 1: ("08:30", "20:00"), 2: ("08:30", "20:00"),
            3: ("08:30", "21:00"), 4: ("08:30", "21:00"), 5: ("08:30", "21:00"),
            6: ("08:30", "13:00")}

# Planning des small groups (jour, heure de début). Aucun small group le dimanche.
COURS = {
    "pilates_tapis":    [(0, "12:15"), (2, "17:30"), (3, "18:45"), (5, "10:00")],
    "pilates_reformer": [(0, "17:30"), (1, "12:15"), (2, "09:30"), (3, "17:30"), (4, "12:15"), (5, "09:00")],
    "reathle":          [(0, "18:45"), (1, "17:30"), (3, "12:15"), (4, "17:30"), (5, "11:00")],
    "mobilite":         [(1, "18:45"), (2, "12:15"), (4, "18:45"), (5, "10:15")],
    "yoga":             [(1, "12:15"), (2, "18:45"), (3, "19:45"), (4, "19:45")],
}
FROID = ["bain_froid", "contraste"]          # jamais le même jour qu'une séance de force
FORCE = ["pilates_reformer", "reathle"]

# Messages hebdomadaires de l'espace personnel (semaine 1 à 6)
MESSAGES = {
    "souffler": [
        "Semaine 1 : on installe le rythme. Gardez la même heure de coucher et de lever, même le week-end : la régularité compte autant que la durée.",
        "Semaine 2 : pendant le Neurorelax, laissez la respiration ralentir vers 6 cycles par minute. C'est ce rythme qui calme le système nerveux.",
        "Semaine 3 : le sauna du soir aide à s'endormir s'il a lieu 1 à 2 h avant le coucher. Pensez à bien vous hydrater.",
        "Semaine 4 : notez le soir une chose qui s'est bien passée. Ça prend 30 secondes et ça aide à couper.",
        "Semaine 5 : écrans hors de la chambre, lumière douce le soir. Votre corps prépare le sommeil 1 à 2 h à l'avance.",
        "Semaine 6 : dernière semaine. Refaites votre bilan pour voir l'évolution de votre stress et de votre sommeil.",
    ],
    "recuperer": [
        "Semaine 1 : le contraste se fait idéalement après les séances les plus dures, pas après une séance de musculation.",
        "Semaine 2 : la récupération commence dans l'assiette. Des protéines et des glucides dans l'heure après l'effort.",
        "Semaine 3 : le sommeil reste le premier outil de récupération. Visez 7 à 9 h.",
        "Semaine 4 : écoutez la fatigue. Si vos jambes sont lourdes plusieurs jours, allégez l'entraînement.",
        "Semaine 5 : la mobilité régulière garde l'amplitude que l'entraînement a tendance à réduire.",
        "Semaine 6 : dernière semaine. Refaites votre bilan pour mesurer votre récupération.",
    ],
    "accompagner": [
        "Semaine 1 : bouger est sans danger, même si ça tire un peu. Une douleur jusqu'à 3 ou 4 sur 10 pendant la séance, c'est acceptable.",
        "Semaine 2 : la douleur n'est pas toujours un signe de dégât. Le système nerveux peut devenir trop protecteur, et le mouvement le rassure.",
        "Semaine 3 : la régularité compte plus que l'intensité. Deux séances par semaine, c'est le bon rythme.",
        "Semaine 4 : fin de la cure de photobiomodulation. Notez comment vous vous sentez.",
        "Semaine 5 : reprenez petit à petit une activité que vous aviez arrêtée à cause de la douleur.",
        "Semaine 6 : dernière semaine. Refaites votre bilan pour voir l'évolution de votre confort.",
    ],
    "renforcer": [
        "Semaine 1 : 48 h entre deux séances de renforcement, c'est le temps que le muscle met à se reconstruire.",
        "Semaine 2 : une source de protéines à chaque repas aide à construire le muscle.",
        "Semaine 3 : on augmente la charge petit à petit. C'est la progression qui fait les gains.",
        "Semaine 4 : pas de froid juste après la séance : il freine les gains de muscle. Le sauna, oui.",
        "Semaine 5 : marchez aussi au quotidien. Le renforcement marche encore mieux avec un peu d'endurance.",
        "Semaine 6 : dernière semaine. Refaites votre bilan pour mesurer vos progrès.",
    ],
    "longevite": [
        "Semaine 1 : la force musculaire est l'un des meilleurs marqueurs de santé quand on vieillit. On la travaille 2 fois par semaine.",
        "Semaine 2 : le sauna fréquent est associé à une meilleure santé cardiovasculaire. Hydratez-vous bien.",
        "Semaine 3 : ajoutez 2 ou 3 sorties d'endurance par semaine, à une allure où vous pouvez parler.",
        "Semaine 4 : la régularité du sommeil compte autant que sa durée.",
        "Semaine 5 : l'équilibre se travaille aussi : tenez sur un pied en vous brossant les dents.",
        "Semaine 6 : dernière semaine. Refaites votre bilan, et pensez au test VO2 de contrôle.",
    ],
}
