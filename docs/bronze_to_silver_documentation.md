# Transformation Bronze vers Silver

Le job `spark.streaming.bronze_to_silver` lit la table Delta brute `data/bronze/claims_stream`, parse le JSON avec un schéma explicite et convertit les dates et nombres en types Spark. Les déclarations valides vont dans `data/silver/claims_stream`. Les messages mal formés ou en violation des contrôles métier vont dans `data/silver/claims_rejected` avec leur JSON original et les motifs de rejet.

Les contrôles vérifient les champs requis, le type d'événement, la cohérence des dates et du délai de déclaration, les montants et plafonds, les âges, les compteurs et l'heure. Le label `fraud_label` et `approved_amount` ne font pas partie du schéma Silver. Les deux flux ont des sous-dossiers de checkpoint distincts dans `data/silver/_checkpoints/bronze_to_silver`.

## Exécution

Installer les dépendances Spark si ce n'est pas déjà fait :

```powershell
python -m pip install -r requirements-spark.txt
```

Démarrer le traitement continu :

```powershell
python -m spark.streaming.bronze_to_silver
```

Drainer les fichiers Bronze actuellement disponibles puis quitter :

```powershell
python -m spark.streaming.bronze_to_silver --once
```

Le job suppose que `data/bronze/claims_stream` existe et est une table Delta créée par l'étape d'ingestion. Un checkpoint existant sert à reprendre la lecture. Les sorties Silver et de rejet sont append-only; ne supprimez pas les checkpoints pour redémarrer une requête déjà utilisée.
