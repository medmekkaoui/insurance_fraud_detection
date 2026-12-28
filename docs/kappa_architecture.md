# Architecture Kappa et rejeu

## Choix

Le chemin des déclarations utilise une architecture Kappa. PostgreSQL constitue la source opérationnelle du prototype. Debezium lit son journal logique et publie les instantanés initiaux ainsi que les insertions, mises à jour et suppressions dans Kafka. Spark Structured Streaming consomme le même topic pour alimenter Bronze puis maintenir Silver. Une modification de la logique peut être rejouée depuis le journal Kafka avec un nouveau checkpoint et un nouveau préfixe de tables.

Le choix Kappa évite de maintenir une transformation batch distincte de la transformation temps réel. Le snapshot initial de Debezium envoie les lignes déjà présentes dans PostgreSQL au topic CDC, ce qui fournit l'historique d'amorçage. Les tables Gold sont des vues matérialisées recalculées depuis l'état Silver. L'entraînement du modèle reste une tâche batch hors du chemin d'événements, car il utilise des étiquettes synthétiques qui ne sont pas publiées dans le topic.

## Flux

1. Le générateur crée `data/raw/claims.csv` avec 20 000 lignes synthétiques.
2. `load_claims_postgres.py` charge ces lignes dans `insurance.claims`. Les colonnes `fraud_label` et `approved_amount` ne sont pas présentes dans la table CDC.
3. Kafka Connect exécute le connecteur Debezium PostgreSQL. Le snapshot initial et les changements ultérieurs arrivent dans `claims-cdc.insurance.claims`.
4. Spark Structured Streaming écrit le JSON CDC brut, les offsets et l'horodatage Kafka dans Bronze Delta.
5. Silver applique les règles métier et les contrôles Great Expectations. La table représente l'état courant par `claim_id`. Les mises à jour remplacent la ligne correspondante et les suppressions la retirent.
6. Spark SQL recalcule les tables Gold, et Spark MLlib calcule les scores de risque.
7. Streamlit lit Gold. Airflow orchestre le chemin. MLflow conserve les paramètres et métriques d'entraînement. Prometheus collecte les métriques Kafka que Grafana affiche.

Le topic CDC utilise des checkpoints distincts des anciens flux locaux pour ne pas réutiliser les offsets d'un autre topic.

## Démonstration du rejeu

La rétention de démonstration Kafka est portée à 30 jours. Depuis PowerShell, le rejeu utilise un identifiant de sortie inédit. Les anciennes tables et checkpoints restent en place.

```powershell
python scripts/generate_claims.py
python -m pip install -r requirements-kafka.txt
docker compose --profile full up -d --build
python scripts/load_claims_postgres.py
python scripts/register_debezium_connector.py
python scripts/wait_for_claims_topic.py
```

Après le premier chargement et la création des tables, un rejeu complet se lance ainsi :

```powershell
.\scripts\replay_kappa.ps1 -ReplayId replay-001
```

Pour produire un nouvel événement CDC après le snapshot, choisir un identifiant présent dans le jeu de données et une valeur de montant valide :

```powershell
python scripts/update_claim_postgres.py CLM0000001 --claim-amount 1234.56
.\scripts\run_spark_step.ps1 -Step bronze -Topic claims-cdc.insurance.claims -BronzeCheckpoint data/bronze/_checkpoints/claims_stream_cdc
.\scripts\run_spark_step.ps1 -Step silver -SilverCheckpoint data/silver/_checkpoints/bronze_to_silver_cdc
.\scripts\run_spark_step.ps1 -Step gold
```

## Limites

La plateforme est une démonstration locale à un seul broker Kafka et un seul PostgreSQL. Le jeu de données est synthétique. La rétention de 30 jours borne la période de rejeu. Le job d'entraînement MLlib lit le CSV batch, puis le job Gold applique le modèle aux événements Silver. Ce prototype ne constitue pas un service de décision en production.
