# Dashboard des tables Gold de Silo

Le dashboard Streamlit lit directement les tables Delta Gold du bucket Silo avec `deltalake` (delta-rs). Il affiche les volumes et montants, les scores de risque et les filtres par région et formule de contrat.

## Entraîner le modèle et calculer les scores

Avant le premier affichage des scores, exécuter depuis la racine du projet :

```powershell
.\scripts\run_spark_step.ps1 -Step train-model
.\scripts\run_spark_step.ps1 -Step gold
```

Le modèle Random Forest Spark MLlib apprend sur le label synthétique `fraud_label` dans `data/raw/claims.csv`. Le label n'est jamais utilisé comme variable d'entrée du modèle. Les données sont séparées en 80 % pour l'apprentissage et 20 % pour l'évaluation. AUC ROC, précision, rappel, F1 et taux de classe positive sont enregistrés dans `data/models/fraud_risk_metrics.json`; le modèle est enregistré dans Silo sous `models/fraud_risk_random_forest`.

Gold produit `claims_fraud_risk`, avec un score de probabilité de 0 à 100, une prédiction binaire et une classe par sinistre, ainsi que `fraud_risk_summary`, agrégé par niveau. Les classes de triage affichées sont faible sous 10 %, moyen de 10 % à moins de 30 %, élevé à partir de 30 %. Elles sont distinctes de la prédiction binaire du Random Forest, qui garde son seuil standard de 50 %. Ces seuils sont à valider sur des dossiers réels. C'est un prototype entraîné sur des données synthétiques; un score élevé ne prouve pas une fraude.

## Lancer le dashboard

Installer les dépendances depuis la racine :

```powershell
python -m pip install -r requirements-dashboard.txt
```

Puis lancer :

```powershell
.\scripts\run_dashboard.ps1
```

Ouvrir `http://localhost:8501`. Silo doit être actif sur `http://localhost:9000`; les identifiants sont lus depuis `.env`. Les tables sont mises en cache 60 secondes. Utiliser `Rerun` pour relire immédiatement les données après un recalcul Gold.
