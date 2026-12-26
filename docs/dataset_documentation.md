# Dataset synthétique de sinistres automobiles

Le générateur produit par défaut 20 000 déclarations au format CSV UTF-8 dans `data/raw/claims.csv`. Il utilise uniquement la bibliothèque standard Python et une graine fixe (2026 par défaut), pour rendre les résultats reproductibles.

## Colonnes

| Colonne | Description |
| --- | --- |
| claim_id | Identifiant unique de déclaration. |
| customer_id | Identifiant du client; un client peut avoir plusieurs sinistres. |
| policy_id | Identifiant du contrat associé au client. |
| incident_date | Date de l'incident, entre 2022 et 2025. |
| claim_date | Date de déclaration, égale ou postérieure à l'incident. |
| incident_type | Collision, vol, vandalisme, météo, bris de glace ou incendie. |
| claim_amount | Montant réclamé, positif et inférieur ou égal au plafond. |
| approved_amount | Montant approuvé simulé, entre zéro et le montant réclamé. |
| vehicle_age | Âge du véhicule en années. |
| vehicle_type | Catégorie du véhicule. |
| region | Région synthétique. |
| policy_type | Formule basic, standard, premium ou comprehensive. |
| coverage_amount | Plafond associé à la formule (15 000 à 100 000). |
| previous_claims | Nombre de sinistres antérieurs simulé. |
| customer_age | Âge du client en années. |
| policy_tenure_months | Ancienneté du contrat en mois. |
| days_between_incident_and_claim | Nombre de jours entre incident et déclaration. |
| police_report_available | Indicateur binaire (1 = rapport disponible). |
| witness_count | Nombre simulé de témoins. |
| claim_channel | Canal web, application, téléphone, agent ou agence. |
| claim_hour | Heure de déclaration, de 0 à 23. |
| fraud_label | Cible binaire: 1 signale un cas potentiellement suspect, 0 sinon. |

## Génération et limites

La génération combine distributions pondérées, variations aléatoires et un comportement latent qui influence plusieurs caractéristiques. Le label est tiré selon une probabilité dépendant de plusieurs signaux combinés, avec du bruit; une caractéristique isolée ne détermine donc pas l'étiquette. Le taux de la classe positive est conçu pour rester généralement autour de 8–15 %, sans garantie exacte pour les petits échantillons.

Ces données sont fictives et ne représentent ni une population réelle, ni une définition validée de la fraude. Les corrélations sont artificielles et ne doivent pas servir à une décision réelle ou à mesurer les performances en production. `fraud_label` est une cible d'entraînement et ne doit pas être fournie comme caractéristique au modèle.

## Commandes

À la racine du dépôt:

```powershell
python scripts/generate_claims.py
python scripts/generate_claims.py --rows 30000 --seed 42
python src/data/validate_dataset.py
python -m pytest tests/test_dataset.py -v
```

Le validateur vérifie les colonnes requises, les champs vides, l'unicité des identifiants et les principales contraintes de dates, montants, âges, compteurs et indicateurs binaires. Il retourne le code 1 quand le fichier est invalide.
