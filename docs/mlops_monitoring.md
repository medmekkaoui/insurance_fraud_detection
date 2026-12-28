# Orchestration et supervision locale

## Airflow et MLflow

Le profil Docker Compose `full` ajoute Airflow et MLflow. Le DAG manuel `insurance_claims_kappa_pipeline` génère le CSV, charge PostgreSQL, enregistre le connecteur Debezium, attend les premiers messages, puis exécute Bronze, Silver avec Great Expectations, l'entraînement MLlib et Gold.

L'entraînement envoie à MLflow les paramètres, métriques ROC AUC, précision, rappel, F1 et taux de prédictions positives lorsque `MLFLOW_TRACKING_URI` est défini. L'interface MLflow locale est disponible sur `http://localhost:5000`.

## Prometheus et Grafana

Kafka Exporter expose les métriques du broker sur le réseau Compose. Prometheus les collecte toutes les quinze secondes et Grafana charge automatiquement le tableau `Insurance Claims Kafka Monitoring`.

- Prometheus : `http://localhost:9090`
- Grafana : `http://localhost:3000`
- Airflow : `http://localhost:8080`
- API Kafka Connect : `http://localhost:8083`

Les mots de passe de démonstration sont définis dans `.env`. Le profil `full` est réservé au poste local et ne fournit pas une configuration de production.

```powershell
Copy-Item .env.example .env
# Remplacer les mots de passe de démonstration dans .env
docker compose --profile full up -d --build
```

Dans Airflow, lancer manuellement le DAG `insurance_claims_kappa_pipeline`. Les données générées et les modèles restent dans les volumes ou dossiers du projet ignorés par Git.
