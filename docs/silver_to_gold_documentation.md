# Agrégats Gold et scores de risque

Le job batch `spark.batch.silver_to_gold` lit la table Delta Silver, applique le modèle Spark MLlib entraîné, puis écrit cinq tables sous `gold/analytics` :

- `claims_by_month` : nombre et montants par mois d'incident ;
- `claims_by_incident_type` : nombre, total, moyenne et maximum par incident ;
- `claims_by_region_policy` : nombre, total et moyenne par région et contrat ;
- `claims_fraud_risk` : probabilité estimée, score 0–100, prédiction binaire et classe par sinistre ;
- `fraud_risk_summary` : volumes, prédictions positives et montants par classe de risque.

Avant le premier calcul Gold avec scores, entraîner le Random Forest sur le dataset étiqueté `data/raw/claims.csv` :

```powershell
.\scripts\run_spark_step.ps1 -Step train-model
.\scripts\run_spark_step.ps1 -Step gold
```

Le label `fraud_label` est la cible d'apprentissage, jamais une variable de prédiction. La validation utilise une partition aléatoire 80/20 et calcule AUC ROC, précision, rappel et F1 pour la classe fraude. Ces métriques sont enregistrées dans `data/models/fraud_risk_metrics.json`; le modèle est sauvegardé dans Silo sous `models/fraud_risk_random_forest`.

Les niveaux de triage sont faible (< 10 %), moyen (10 % à moins de 30 %) et élevé (≥ 30 %). Ils sont distincts de la colonne binaire `fraud_prediction`, calculée avec le seuil standard de 50 % du Random Forest. Les scores servent à trier les dossiers pour vérification et ne confirment pas une fraude.
