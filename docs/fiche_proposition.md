# Fiche de proposition du projet

## Titre

Plateforme Big Data de suivi et de priorisation des déclarations de sinistres automobiles

## Problème métier

Les équipes d’assurance doivent centraliser des déclarations reçues au fil de l’eau, vérifier leur qualité et repérer celles qui méritent un examen manuel. Le prototype étudie comment une chaîne de données distribuée peut conserver les événements de sinistres, produire des indicateurs et afficher un score expérimental.

## Sources de données

Le projet génère 20 000 déclarations synthétiques avec un script Python reproductible. Les lignes sont chargées dans PostgreSQL. Debezium capture le snapshot initial et les changements ultérieurs via le journal logique PostgreSQL et les publie dans Kafka. La génération est synthétique, et ne constitue pas une source de données réelles.

## Architecture retenue

Architecture Kappa. Le topic CDC Kafka contient le snapshot initial et les changements. Spark consomme ce journal pour construire Bronze et maintenir l’état Silver. Un rejeu emploie un nouveau checkpoint et un nouveau préfixe Delta. Les avantages sont un chemin commun et une procédure de rejeu simple. Les limites sont la dépendance à la rétention Kafka et au coût d’un rejeu complet.

## Questions et indicateurs

- Quels volumes et montants observe-t-on par mois, type d’incident, région et formule ?
- Quelles déclarations le modèle classe-t-il comme présentant un risque supérieur ?
- Indicateurs : nombre de sinistres, sommes et moyennes de montants, score moyen et maximum, AUC ROC, précision, rappel et F1.

## Données personnelles et mesures

Le jeu est synthétique et les identifiants sont générés. Aucun dossier d’assuré réel ne doit être utilisé dans la démonstration. Les secrets du poste restent dans `.env`, ignoré par Git. Le prototype local ne constitue pas une implémentation RGPD pour une source réelle. Le catalogue et les limites de sécurité sont dans `governance/`.

## Répartition proposée

La répartition est une proposition et doit être confirmée par les trois membres avant remise.

| Membre | Domaine proposé |
|---|---|
| Mohamed Mekkaoui | Ingestion, PostgreSQL CDC, Debezium et Kafka |
| Oussama Mennoun | Lakehouse Delta, qualité, Spark SQL et analytics |
| Rayane Ait Ali | MLlib, orchestration, dashboard et gouvernance |

## Validation du sujet

Date de remise au professeur : à renseigner. Décision du professeur : à renseigner. Cette fiche a été préparée à partir de l’état du dépôt et ne prouve pas une validation antérieure.
