# Gouvernance, sécurité et RGPD

## Données utilisées

Le prototype utilise un générateur déterministe de données synthétiques. Aucun fichier de clients réels n'est prévu. Les champs `customer_id` et `policy_id` sont des identifiants générés, et ne permettent pas d'identifier une personne réelle.

## Contrôles présents dans le prototype

- Les secrets locaux sont lus depuis `.env`, exclu du dépôt Git.
- Le producteur Kafka et le modèle excluent `fraud_label` du flux métier.
- La table PostgreSQL CDC ne contient ni `fraud_label` ni `approved_amount`.
- Bronze conserve les payloads source pour audit. Silver conserve les rejets et leurs motifs. Gold expose des agrégats et des scores.
- Le catalogue de métadonnées est décrit dans `governance/data_catalog.yaml`.

## Limites et règles pour des données réelles

Le profil Compose est réservé au développement local. Il utilise des secrets de démonstration, sans chiffrement TLS, sans authentification centralisée, sans contrôle d'accès fin, sans gestion des droits des personnes et sans politique de conservation automatisée. La présence de noms ou d'identifiants dans un jeu réel demanderait une analyse d'impact, une base légale, une minimisation documentée, une durée de conservation, des droits d'accès, des procédures d'effacement et des mécanismes de protection adaptés avant toute utilisation.

Les données synthétiques permettent de tester la chaîne. Les résultats du modèle ne doivent pas être utilisés pour prendre une décision concernant une personne.
