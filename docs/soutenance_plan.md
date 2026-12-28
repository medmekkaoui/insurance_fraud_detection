# Plan de soutenance

Plan de 12 diapositives, page de titre comprise. Les mesures de modèle sont celles déjà calculées sur 20 000 lignes synthétiques et 3 864 exemples de test. Les captures à ajouter doivent provenir de l’exécution réelle du projet.

## 1. Page de titre

**Plateforme Big Data de suivi des sinistres automobiles**  
Mohamed Mekkaoui · Oussama Mennoun · Rayane Ait Ali  
Processus décisionnel Big Data

## 2. Besoin métier et objectif

- Centraliser les déclarations reçues au fil de l’eau.
- Vérifier les données et conserver l’historique des changements.
- Fournir des indicateurs et un score expérimental pour prioriser une revue manuelle.

## 3. Architecture Kappa

Montrer le flux PostgreSQL → Debezium/Kafka Connect → Kafka CDC → Spark → Bronze → Silver + Great Expectations → Gold → Streamlit. Ajouter Airflow pour l’orchestration, MLflow pour les expériences, Prometheus/Grafana pour Kafka.

## 4. Source et ingestion CDC

- Générateur déterministe de 20 000 sinistres synthétiques.
- Chargement de la source PostgreSQL.
- Snapshot initial et changements capturés par Debezium.
- Démonstration d’une mise à jour et de son événement CDC.

## 5. Lakehouse Delta

- Bronze conserve les messages JSON et les métadonnées Kafka.
- Silver typage, règles métier, rejets, et état courant par identifiant.
- Gold agrégats métier et table des scores.
- Ajouter une capture du bucket Silo contenant les couches.

## 6. Qualité des données

- Spark sépare les événements acceptés et rejetés.
- Great Expectations vérifie les colonnes obligatoires, les montants, les plages d’âge et l’unicité des identifiants dans chaque micro-batch.
- Les rapports de validation ne contiennent pas de lignes de sinistre.

## 7. Analytics et dashboard

- Agrégats par mois, type d’incident, région et formule.
- Filtres et indicateurs Streamlit.
- Ajouter une capture réelle du dashboard.

## 8. Modèle Spark MLlib

- Random Forest.
- Encodage des catégories, assemblage des caractéristiques numériques et catégorielles.
- Le label synthétique sert de cible et n’entre pas dans les caractéristiques.

## 9. Résultats et limites du modèle

- AUC ROC : 0,6191.
- Prévalence positive au test : 9,81 %.
- Au seuil de 50 %, le modèle ne prédit aucun positif. Précision, rappel et F1 valent zéro.
- Le score sert à l’expérimentation, pas à une décision réelle.

## 10. Orchestration et supervision

- DAG Airflow : génération, chargement PostgreSQL, enregistrement Debezium, Bronze, Silver, entraînement et Gold.
- MLflow conserve paramètres et mesures d’entraînement.
- Grafana affiche les brokers, offsets et retards de groupes Kafka à partir de Prometheus.
- Ajouter des captures réelles des interfaces si elles sont disponibles.

## 11. Gouvernance et RGPD

- Données synthétiques uniquement.
- Secrets de développement dans `.env`, exclu de Git.
- Catalogue de métadonnées versionné.
- La pile locale n’a ni chiffrement TLS, ni contrôle d’accès fin, ni politique automatisée de conservation. Aucun usage avec des données réelles n’est prévu.

## 12. Démonstration et conclusion

- Lancer le DAG et suivre les tâches.
- Montrer les couches Delta dans Silo, le dashboard, MLflow et Grafana.
- Déclencher une mise à jour PostgreSQL, observer le message CDC, puis mettre à jour Bronze, Silver et Gold.
- Rejouer Kafka vers un préfixe isolé avec `replay_kappa.ps1`.
- Conclure par les limites et les travaux qui restent à valider.
