"""Build an editable 12-slide PowerPoint using only Python's standard library."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from xml.sax.saxutils import escape


OUT = Path(__file__).resolve().parents[1] / "presentation_finale.pptx"
W, H = 12192000, 6858000
BG = "0B1220"
PANEL = "142338"
CYAN = "39C6D8"
WHITE = "F4F7FB"
MUTED = "AEBBCB"
GREEN = "40C98D"
AMBER = "FFB84D"
RED = "F06B72"


def emu(value: float) -> int:
    return round(value * 914400)


def rgb(hex_color: str) -> str:
    return f'<a:solidFill><a:srgbClr val="{hex_color}"/></a:solidFill>'


def shape_xml(sid: int, name: str, x: float, y: float, w: float, h: float,
              text: str = "", *, fill: str | None = None, line: str | None = None,
              size: int = 20, color: str = WHITE, bold: bool = False,
              radius: bool = False, align: str = "l", valign: str = "ctr",
              margin: int = 91440) -> str:
    geom = "roundRect" if radius else "rect"
    solid = rgb(fill) if fill else "<a:noFill/>"
    line_xml = (f'<a:ln w="12700">{rgb(line)}<a:prstDash val="solid"/></a:ln>'
                if line else "<a:ln><a:noFill/></a:ln>")
    paragraphs = []
    for line_text in text.split("\n") if text else [""]:
        paragraphs.append(
            f'<a:p><a:pPr algn="{align}"/><a:r><a:rPr lang="fr-FR" sz="{size * 100}" '
            f'b="{1 if bold else 0}">{rgb(color)}<a:latin typeface="Aptos"/></a:rPr>'
            f'<a:t xml:space="preserve">{escape(line_text)}</a:t></a:r>'
            f'<a:endParaRPr lang="fr-FR" sz="{size * 100}"/></a:p>'
        )
    text_body = (
        f'<p:txBody><a:bodyPr wrap="square" lIns="{margin}" rIns="{margin}" '
        f'tIns="{margin}" bIns="{margin}" anchor="{valign}"/><a:lstStyle/>'
        + "".join(paragraphs) + "</p:txBody>"
    )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{escape(name)}"/>'
        f'<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/>'
        f'<a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm><a:prstGeom prst="{geom}"><a:avLst/>'
        f'</a:prstGeom>{solid}{line_xml}</p:spPr>{text_body}</p:sp>'
    )


def slide_xml(shapes: list[str], number: int, *, dark: bool = True) -> str:
    bg = BG if dark else "FFFFFF"
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
<p:cSld><p:bg><p:bgPr>{rgb(bg)}<a:effectLst/></p:bgPr></p:bg><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>{''.join(shapes)}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'''


def base(title: str, subtitle: str, number: int) -> list[str]:
    s = [shape_xml(2, "Titre", .65, .45, 12.05, .58, title, size=28, color=WHITE, bold=True)]
    if subtitle:
        s.append(shape_xml(3, "Sous-titre", .68, 1.08, 11.9, .42, subtitle,
                           size=13, color=MUTED))
    s.append(shape_xml(90, "Pied de page", .68, 7.12, 11.9, .18,
                       f"Projet Processus décisionnel Big Data     {number:02d} / 12",
                       size=9, color=MUTED, valign="ctr", margin=0))
    return s


def text_block(s: list[str], x: float, y: float, w: float, title: str,
               body: str, color: str = CYAN, h: float = 1.18) -> None:
    first_id = 200 + len(s) * 10
    s.append(shape_xml(first_id, "Panneau", x, y, w, h, fill=PANEL, radius=True))
    s.append(shape_xml(first_id + 1, "Accent", x + .18, y + .16, .08, h - .32,
                       fill=color, radius=True))
    s.append(shape_xml(first_id + 2, "Titre de panneau", x + .38, y + .13,
                       w - .55, .32, title, size=16, bold=True))
    s.append(shape_xml(first_id + 3, "Texte de panneau", x + .38, y + .45,
                       w - .58, h - .55, body, size=15, color=MUTED, valign="t"))


def build_slides() -> list[str]:
    slides: list[str] = []
    # 1. Cover
    s = [shape_xml(2, "Kicker", .82, .7, 6.6, .3, "PROJET BIG DATA", size=13, color=CYAN, bold=True),
         shape_xml(3, "Titre", .8, 1.25, 7.3, 1.6,
                   "Plateforme d’analyse\ndes sinistres automobiles", size=31, bold=True, valign="t"),
         shape_xml(4, "Sous-titre", .84, 3.15, 6.7, .72,
                   "Kafka, Spark, Delta Lake, Silo et MLlib", size=17, color=MUTED, valign="t"),
         shape_xml(5, "Auteurs", .84, 5.75, 7.0, .62,
                   "Mohamed Mekkaoui  |  Oussama Mennoun  |  Rayane Ait Ali", size=13, color=WHITE),
         shape_xml(6, "Cours", .84, 6.43, 5.5, .3, "Processus décisionnel Big Data · 2026–2027", size=11, color=MUTED)]
    # Editable abstract data-flow illustration
    for i, (x, label, col) in enumerate([(8.6, "CDC", CYAN), (9.85, "DELTA", GREEN), (11.1, "ML", AMBER)]):
        s.append(shape_xml(10+i, f"Nœud {label}", x, 2.25, 1.05, 1.05,
                           label, fill=PANEL, line=col, size=13, color=col,
                           bold=True, radius=True, align="ctr"))
    s.append(shape_xml(20, "Flux", 8.6, 3.9, 3.55, .13, fill=CYAN, radius=True))
    s.append(shape_xml(21, "Périmètre", 8.45, 4.35, 3.85, .72,
                       "Prototype local\nDonnées synthétiques", size=13, color=MUTED, align="ctr"))
    s.append(shape_xml(90, "Numéro", .84, 7.12, 2, .18, "01 / 12", size=9, color=MUTED, margin=0))
    slides.append(slide_xml(s, 1))

    # 2. Summary / compliance truth
    s = base("Un prototype riche, une intégration Airflow encore à stabiliser",
             "Les briques sont présentes; la preuve de bout en bout reste incomplète.", 2)
    text_block(s, .75, 1.85, 3.85, "Réalisé", "CDC PostgreSQL → Kafka\nBronze, Silver, Gold\nDashboard métier", GREEN, 2.05)
    text_block(s, 4.75, 1.85, 3.85, "Mesuré", "20 000 exemples synthétiques\nAUC ROC : 0,6191\n9 tests Python réussis", CYAN, 2.05)
    text_block(s, 8.75, 1.85, 3.85, "À confirmer", "Run Airflow complet\nRapport GX et run MLflow\nRejeu Kappa démontré", AMBER, 2.05)
    s.append(shape_xml(60, "Conclusion", .95, 4.55, 11.4, .8,
                       "État présenté sans confondre code livré et exécution réussie.",
                       size=21, color=WHITE, bold=True, align="ctr"))
    slides.append(slide_xml(s, 2))

    # 3. Business
    s = base("Le projet suit une déclaration de sinistre de la source à l’analyse",
             "Objectif : centraliser les événements, vérifier leur qualité et restituer des indicateurs.", 3)
    text_block(s, .9, 2.0, 3.7, "Entrée", "Déclarations automobiles\nSource PostgreSQL + CDC", CYAN, 1.65)
    text_block(s, 4.8, 2.0, 3.7, "Traitement", "Historique Kafka\nNettoyage et règles métier", GREEN, 1.65)
    text_block(s, 8.7, 2.0, 3.7, "Sortie", "Agrégats Gold\nDashboard et score expérimental", AMBER, 1.65)
    s.append(shape_xml(70, "Limite", 1.1, 4.55, 11.1, .85,
                       "Les données et labels sont synthétiques; le score n’est pas validé pour une décision réelle.",
                       size=17, color=WHITE, align="ctr", fill=PANEL, radius=True))
    slides.append(slide_xml(s, 3))

    # 4. Architecture
    s = base("Le chemin Kappa réutilise Kafka pour le snapshot et les changements",
             "Le modèle est un traitement batch d’apprentissage autour du chemin CDC.", 4)
    labels = [("PostgreSQL", "source"), ("Debezium", "capture CDC"), ("Kafka", "topic claims"),
              ("Spark", "Structured Streaming"), ("Delta", "Bronze → Silver → Gold"), ("Streamlit", "dashboard")]
    x0, boxw, gap = .55, 1.85, .27
    for i, (head, body) in enumerate(labels):
        x = x0 + i * (boxw + gap)
        s.append(shape_xml(10+i, f"{head}", x, 2.55, boxw, .7, head, fill=PANEL,
                           line=CYAN if i in [0, 2, 4] else GREEN, size=13, bold=True,
                           radius=True, align="ctr"))
        s.append(shape_xml(20+i, f"{head} détail", x-.02, 3.35, boxw+.04, .56,
                           body, size=10, color=MUTED, align="ctr", valign="t"))
        if i < len(labels)-1:
            s.append(shape_xml(40+i, "Flèche", x+boxw+.035, 2.85, gap-.07, .11,
                               fill=CYAN, radius=True))
    text_block(s, 1.0, 4.7, 5.25, "Orchestration", "Airflow ordonne les tâches et leurs dépendances.", AMBER, 1.0)
    text_block(s, 6.65, 4.7, 5.25, "Suivi", "MLflow suit les expériences; Prometheus/Grafana surveillent Kafka.", CYAN, 1.0)
    slides.append(slide_xml(s, 4))

    # 5. Medallion / GX
    s = base("Bronze conserve l’événement, Silver contrôle, Gold sert le métier",
             "Les couches Delta sont stockées dans le bucket Silo insurance-fraud-data.", 5)
    text_block(s, .85, 1.85, 3.75, "Bronze", "JSON brut et métadonnées Kafka\nCheckpoint de lecture", CYAN, 2.0)
    text_block(s, 4.8, 1.85, 3.75, "Silver + GX", "Données typées et validées\nRejets séparés et motivés", GREEN, 2.0)
    text_block(s, 8.75, 1.85, 3.75, "Gold", "Agrégats métier et scores\nSource du dashboard", AMBER, 2.0)
    s.append(shape_xml(65, "Note GX", 1.05, 4.5, 11.2, .8,
                       "Le code Great Expectations existe. Un rapport de validation doit être confirmé après un run Silver réussi.",
                       size=15, color=MUTED, align="ctr", fill=PANEL, radius=True))
    slides.append(slide_xml(s, 5))

    # 6. CDC and replay
    s = base("Le CDC est configuré; le rejeu est codé mais reste à démontrer",
             "Le topic claims-cdc.insurance.claims reçoit le snapshot et les changements Debezium.", 6)
    text_block(s, .9, 1.85, 5.5, "Fonctionnement", "PostgreSQL envoie un snapshot initial.\nDebezium publie ensuite les insertions, mises à jour et suppressions.\nSpark ajoute les offsets et horodatages Kafka en Bronze.", CYAN, 2.5)
    text_block(s, 6.75, 1.85, 5.5, "Rejeu Kappa", "Le script repart de earliest.\nIl crée des checkpoints et un préfixe Silo dédiés.\nL’exécution complète n’a pas encore été vérifiée.", AMBER, 2.5)
    s.append(shape_xml(70, "Label", 1.15, 5.0, 11.0, .62,
                       "Le label fraud_label reste hors du flux opérationnel CDC.",
                       size=16, color=WHITE, bold=True, align="ctr"))
    slides.append(slide_xml(s, 6))

    # 7. Analytics/dashboard
    s = base("Gold restitue des indicateurs par mois, incident et contrat",
             "La capture du dashboard montre cinq déclarations chargées depuis les tables Gold.", 7)
    for i,(n,v,c) in enumerate([("Déclarations", "5", CYAN), ("Montant total", "22 344,92", GREEN),
                                ("Montant moyen", "4 468,98", AMBER), ("Type fréquent", "theft", CYAN)]):
        x=.8+i*3.15
        s.append(shape_xml(10+i,"Carte",x,2.0,2.85,1.65,fill=PANEL,radius=True))
        s.append(shape_xml(20+i,"Libellé",x+.15,2.25,2.55,.3,n,size=13,color=MUTED,align="ctr"))
        s.append(shape_xml(30+i,"Valeur",x+.12,2.75,2.6,.55,v,size=24,color=c,bold=True,align="ctr"))
    text_block(s, 1.1, 4.55, 5.2, "Analyses", "Volume mensuel\nTypes d’incident\nRégion et formule", CYAN, 1.6)
    text_block(s, 6.8, 4.55, 5.2, "Lecture", "Vue descriptive du lot présent\nAucun score de risque réel validé", AMBER, 1.6)
    slides.append(slide_xml(s, 7))

    # 8. ML results
    s = base("Le modèle classe modestement et ne prédit aucun positif à 50 %",
             "Random Forest Spark MLlib · 20 000 lignes synthétiques · test de 3 864 lignes.", 8)
    metrics = [("AUC ROC", "0,6191"), ("Prévalence positive", "9,81 %"),
               ("Précision / rappel / F1", "0 / 0 / 0"), ("Positifs prédits à 50 %", "0 %")]
    for i,(label,value) in enumerate(metrics):
        y=1.85+i*1.0
        s.append(shape_xml(10+i,"Ligne métrique",.95,y,11.25,.75,fill=PANEL,radius=True))
        s.append(shape_xml(20+i,"Nom métrique",1.2,y+.1,6.7,.5,label,size=15,color=MUTED))
        s.append(shape_xml(30+i,"Valeur",8.5,y+.08,3.25,.52,value,size=20,color=AMBER if i else CYAN,bold=True,align="r"))
    s.append(shape_xml(60,"Mise en garde",1.0,6.05,11.1,.46,
                       "Résultat pédagogique uniquement; pas de décision sur une personne.",
                       size=14,color=RED,bold=True,align="ctr"))
    slides.append(slide_xml(s, 8))

    # 9. Airflow/MLflow
    s = base("Airflow orchestre, mais le run complet n’est pas encore réussi",
             "État observé le 27 décembre 2026 à 17:47 UTC.", 9)
    text_block(s, .95, 1.85, 5.4, "Tâches préparatoires", "Génération, chargement PostgreSQL,\nconnecteur Debezium et attente CDC : succès.", GREEN, 1.75)
    text_block(s, 6.75, 1.85, 5.4, "Bronze", "Statut Airflow : restarting.\nLe journal signale un conflit d’écriture concurrente Delta.", RED, 1.75)
    text_block(s, .95, 4.0, 5.4, "Étapes suivantes", "Silver, apprentissage et Gold attendent Bronze.", AMBER, 1.45)
    text_block(s, 6.75, 4.0, 5.4, "MLflow", "Interface disponible; run MLflow de ce pipeline non confirmé.", CYAN, 1.45)
    slides.append(slide_xml(s, 9))

    # 10. Monitoring
    s = base("Grafana confirme Kafka, mais le retard consommateur est sans mesure",
             "Prometheus collecte Kafka Exporter; les panneaux affichent des métriques techniques.", 10)
    text_block(s, .95, 1.95, 3.65, "Broker", "1 broker disponible\nCible Prometheus : up", GREEN, 1.7)
    text_block(s, 4.85, 1.95, 3.65, "Offsets", "Progression courante par topic\nAffichée dans le temps", CYAN, 1.7)
    text_block(s, 8.75, 1.95, 3.65, "Consumer lag", "No data sur la capture\nPas de conclusion sur le retard", AMBER, 1.7)
    s.append(shape_xml(60,"Rôle",1.2,4.7,10.9,.8,
                       "Grafana observe l’infrastructure; il ne calcule pas le score de fraude.",
                       size=17,color=WHITE,align="ctr",fill=PANEL,radius=True))
    slides.append(slide_xml(s, 10))

    # 11. Governance
    s = base("La gouvernance documente le prototype, pas une conformité de production",
             "Les jeux de démonstration sont synthétiques; aucun usage de données réelles n’est prévu.", 11)
    text_block(s, .9, 1.85, 3.7, "Catalogue", "governance/data_catalog.yaml\nGrain, source et champs des tables", CYAN, 2.0)
    text_block(s, 4.8, 1.85, 3.7, "Protection", "Secrets dans .env ignoré par Git\nfraud_label exclu du flux métier", GREEN, 2.0)
    text_block(s, 8.7, 1.85, 3.7, "Limites", "Pas de TLS ni d’accès fin\nPas de rétention automatisée\nPas de processus de droits", AMBER, 2.0)
    s.append(shape_xml(60,"Conclusion RGPD",1.05,4.7,11.1,.8,
                       "Avant des données réelles : base légale, minimisation, durée, droits et sécurité à définir.",
                       size=15,color=WHITE,align="ctr",fill=PANEL,radius=True))
    slides.append(slide_xml(s, 11))

    # 12. Close / action items
    s = base("Trois validations restent prioritaires avant la soutenance",
             "La présentation finale doit refléter uniquement les résultats réellement observés.", 12)
    text_block(s, .9, 1.8, 3.7, "1 · Stabiliser", "Terminer les runs Airflow\nÉviter les exécutions concurrentes\nObtenir Bronze puis Silver", RED, 2.1)
    text_block(s, 4.8, 1.8, 3.7, "2 · Prouver", "Rapport Great Expectations\nRun MLflow\nRejeu Kappa isolé", AMBER, 2.1)
    text_block(s, 8.7, 1.8, 3.7, "3 · Finaliser", "Ajouter captures réelles\nVérifier 15–20 pages\nValider les contributions", CYAN, 2.1)
    s.append(shape_xml(65,"Conclusion",1.05,4.75,11.1,.8,
                       "Le socle est solide pour une démonstration pédagogique; la chaîne automatisée reste à valider.",
                       size=18,color=WHITE,bold=True,align="ctr"))
    slides.append(slide_xml(s, 12))
    return slides


def package() -> None:
    slides = build_slides()
    content_overrides = "".join(
        f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for i in range(1, len(slides) + 1)
    )
    presentation_ids = "".join(f'<p:sldId id="{255+i}" r:id="rId{i+1}"/>' for i in range(len(slides)))
    presentation_rels = ''.join(
        f'<Relationship Id="rId{i+1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
        for i in range(1, len(slides)+1)
    )
    with ZipFile(OUT, "w", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/><Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/><Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/><Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/><Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>{content_overrides}</Types>''')
        z.writestr("_rels/.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/></Relationships>''')
        z.writestr("ppt/presentation.xml", f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>{presentation_ids}</p:sldIdLst><p:sldSz cx="{W}" cy="{H}" type="screen16x9"/><p:notesSz cx="6858000" cy="9144000"/><p:defaultTextStyle/></p:presentation>''')
        z.writestr("ppt/_rels/presentation.xml.rels", f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>{presentation_rels}</Relationships>''')
        z.writestr("ppt/slideMasters/slideMaster1.xml", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld><p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="39C6D8" accent2="40C98D" accent3="FFB84D" accent4="F06B72" accent5="4472C4" accent6="70AD47" hlink="0563C1" folHlink="954F72"/><p:sldLayoutIdLst><p:sldLayoutId id="1" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>''')
        z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/></Relationships>''')
        z.writestr("ppt/slideLayouts/slideLayout1.xml", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1"><p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>''')
        z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/></Relationships>''')
        z.writestr("ppt/theme/theme1.xml", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Insurance Big Data"><a:themeElements><a:clrScheme name="Insurance"><a:dk1><a:srgbClr val="0B1220"/></a:dk1><a:lt1><a:srgbClr val="F4F7FB"/></a:lt1><a:dk2><a:srgbClr val="142338"/></a:dk2><a:lt2><a:srgbClr val="AEBBCB"/></a:lt2><a:accent1><a:srgbClr val="39C6D8"/></a:accent1><a:accent2><a:srgbClr val="40C98D"/></a:accent2><a:accent3><a:srgbClr val="FFB84D"/></a:accent3><a:accent4><a:srgbClr val="F06B72"/></a:accent4><a:accent5><a:srgbClr val="4472C4"/></a:accent5><a:accent6><a:srgbClr val="70AD47"/></a:accent6><a:hlink><a:srgbClr val="0563C1"/></a:hlink><a:folHlink><a:srgbClr val="954F72"/></a:folHlink></a:clrScheme><a:fontScheme name="Aptos"><a:majorFont><a:latin typeface="Aptos Display"/></a:majorFont><a:minorFont><a:latin typeface="Aptos"/></a:minorFont></a:fontScheme><a:fmtScheme name="Insurance"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst><a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst><a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst><a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>''')
        for i, content in enumerate(slides, 1):
            z.writestr(f"ppt/slides/slide{i}.xml", content)
            z.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/></Relationships>''')
        z.writestr("docProps/core.xml", f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>Plateforme d’analyse des sinistres automobiles</dc:title><dc:creator>Mohamed Mekkaoui, Oussama Mennoun, Rayane Ait Ali</dc:creator><dcterms:created xsi:type="dcterms:W3CDTF">{datetime.now(timezone.utc).isoformat()}</dcterms:created></cp:coreProperties>''')
        z.writestr("docProps/app.xml", f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"><Application>PowerPoint</Application><PresentationFormat>On-screen Show (16:9)</PresentationFormat><Slides>{len(slides)}</Slides></Properties>''')
    print(OUT)


if __name__ == "__main__":
    package()
