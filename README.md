
# Insurance Fraud Detection Platform

Plateforme Big Data intelligente pour la détection
des déclarations de sinistres potentiellement frauduleuses.

## Objectif

Analyser les déclarations de sinistres historiques et
les événements reçus en temps réel afin de calculer
un score de risque et faciliter leur vérification.

## Architecture

- Apache Kafka : ingestion des événements
- MinIO : stockage objet
- Delta Lake : Lakehouse
- Apache Spark : traitement distribué
- Spark MLlib : Machine Learning
- Great Expectations : qualité des données
- Apache Airflow : orchestration
- MLflow : suivi des expériences
- Apache Superset : dashboard métier
- Grafana : monitoring

## Dashboard local

Pour afficher les agrégats Gold stockés dans Silo, installe les dépendances dashboard et lance :

```powershell
python -m pip install -r requirements-dashboard.txt
.\scripts\run_dashboard.ps1
```

Le dashboard s'ouvre sur `http://localhost:8501`. Voir `docs/dashboard_silo.md`.

Pour générer les scores de risque présentés dans le dashboard, entraîner le modèle sur le jeu synthétique étiqueté et recalculer Gold :

```powershell
.\scripts\run_spark_step.ps1 -Step train-model
.\scripts\run_spark_step.ps1 -Step gold
```

## Démarrage

Copier le fichier `.env.example` vers `.env`
(si un fichier modèle est fourni), puis lancer :

```bash
docker compose up -d
```

## État du développement

- [x] Structure initiale
- [ ] Infrastructure Kafka et MinIO
- [ ] Génération des données de sinistres
- [ ] Pipeline Bronze / Silver / Gold
- [ ] Machine Learning
- [ ] Orchestration
- [ ] Dashboard et monitoring
