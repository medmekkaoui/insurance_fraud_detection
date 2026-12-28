# Plateforme Big Data de détection de risque de fraude à l'assurance

Prototype local de traitement de déclarations automobiles avec PostgreSQL CDC, Debezium, Kafka, Spark, Delta Lake, Silo, Great Expectations, MLlib et Streamlit.

## Architecture

Le code du flux des déclarations suit une architecture Kappa. Debezium capture le snapshot initial et les changements PostgreSQL dans un topic Kafka. Spark lit ce journal et met à jour les tables Delta Bronze et Silver. Great Expectations valide les micro-batches Silver. Spark SQL matérialise Gold et Spark MLlib calcule les scores. Les configurations Airflow, MLflow et Prometheus/Grafana sont ajoutées pour l’orchestration et la supervision locale. Leur fonctionnement intégré reste à vérifier en démarrant la pile complète.

```text
PostgreSQL → Debezium / Kafka Connect → Kafka CDC → Spark Structured Streaming
                                                     ↓
                    Bronze Delta → Silver Delta + GX → Gold Delta
                                                     ↓
                                             Streamlit

Airflow, MLflow et Prometheus/Grafana sont configurés pour la pile locale
```

Les tables Delta sont dans le bucket Silo `insurance-fraud-data`. Les détails, le rejeu et les limites sont décrits dans [docs/kappa_architecture.md](docs/kappa_architecture.md).

## Démarrage de la démonstration complète

1. Copier `.env.example` vers `.env` uniquement si aucun `.env` local n’existe. Remplacer les mots de passe de démonstration. Ne pas publier `.env`.
2. Depuis PowerShell à la racine du dépôt, installer le pilote PostgreSQL et générer les données.

```powershell
python -m pip install -r requirements-kafka.txt
python scripts/generate_claims.py
docker compose --profile full up -d --build
```

3. Ouvrir Airflow sur `http://localhost:8080`, se connecter avec l’utilisateur `admin` et le mot de passe défini par `AIRFLOW_WEB_PASSWORD` dans `.env`, puis lancer le DAG `insurance_claims_kappa_pipeline`.
4. Consulter le dashboard Streamlit sur `http://localhost:8501`. MLflow est sur `http://localhost:5000` et Grafana sur `http://localhost:3000`.

Le DAG crée le snapshot Debezium à partir des lignes PostgreSQL, puis exécute Bronze, Silver, l’entraînement MLlib et Gold. Il s’agit d’une pile locale de démonstration. Le démarrage du profil complet demande davantage de mémoire que Kafka et Silo seuls.

Pour démarrer seulement Kafka et Silo, sans MLOps ni supervision :

```powershell
docker compose up -d kafka minio
```

## Rejeu Kappa

Le topic Kafka conserve trente jours de messages. Un rejeu intégral va dans un nouveau préfixe Silo et utilise de nouveaux checkpoints.

```powershell
.\scripts\replay_kappa.ps1 -ReplayId replay-001
```

Voir [docs/kappa_architecture.md](docs/kappa_architecture.md) pour publier une modification PostgreSQL et traiter un nouvel événement CDC.

## Modèle et limites

Le modèle Random Forest Spark MLlib utilise un jeu synthétique de 20 000 lignes et un partage apprentissage/test de 80/20. Sur les résultats déjà mesurés, l’AUC ROC est d’environ 0,619 et le modèle ne prédit aucun positif au seuil standard de 50 %. Le score est expérimental et ne doit pas guider une décision réelle.

Les contrôles Great Expectations sont décrits dans [docs/quality_great_expectations.md](docs/quality_great_expectations.md). Les services Airflow, MLflow et Grafana sont expliqués dans [docs/mlops_monitoring.md](docs/mlops_monitoring.md). La gouvernance locale et les limites RGPD sont dans [governance/rgpd_securite.md](governance/rgpd_securite.md).

## État

Les cases indiquent que le code ou la configuration sont présents dans le dépôt. Les validations d’intégration Docker qui nécessitent le démarrage de la pile ne sont pas encore réalisées ici.

- [x] Générateur reproductible de données synthétiques et chargement PostgreSQL
- [x] Capture CDC PostgreSQL avec Debezium et Kafka Connect
- [x] Delta Bronze et Silver avec gestion d’état par `claim_id`
- [x] Contrôles métier Spark et code de validation Great Expectations
- [x] Tables d’agrégats Gold et scoring MLlib
- [x] DAG Airflow et instrumentation MLflow ajoutés, validation intégrée à faire
- [x] Export Kafka vers Prometheus et tableau Grafana provisionnés, validation en exécution à faire
- [x] Dashboard métier Streamlit
- [x] Documentation de gouvernance et fiche de contributions à compléter par les auteurs
- [ ] Vérification du rapport compilé entre 15 et 20 pages
- [ ] Validation des contributions réelles par le trinôme
- [ ] Validation de la fiche de proposition et du sujet par l’enseignant
- [ ] Enregistrement de la soutenance et démonstration en direct
