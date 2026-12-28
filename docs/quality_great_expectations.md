# Qualité Silver avec Great Expectations

Le job Bronze vers Silver conserve les règles métier Spark qui séparent les événements valides et rejetés. Pour chaque micro-batch valide, `quality/gx_silver_validation.py` exécute des Expectations Great Expectations sur le DataFrame Spark avant l'upsert Delta.

Les attentes vérifient l'identifiant de déclaration, son unicité dans le micro-batch, les dates, les bornes de montant et de plafond, l'âge du client et l'heure de déclaration. Un échec bloque le micro-batch. Un petit fichier JSON, sans données de sinistres, conserve l'identifiant de micro-batch, le nombre de lignes et le résultat de chaque expectation dans `data/quality`.

Le contexte GX est créé en mémoire à chaque micro-batch. Les attentes sont versionnées dans le code du projet. Les rapports JSON restent dans le répertoire ignoré `data/quality`.

```powershell
python -m pip install -r requirements-spark.txt
.\scripts\run_spark_step.ps1 -Step silver
```
