# Producteur Kafka de déclarations

Le module `kafka.producers.claims_producer` lit `data/raw/claims.csv`, vérifie la présence des colonnes utiles, convertit les types puis publie un événement JSON UTF-8 dans `insurance-claims`. Les messages sont produits dans l'ordre du CSV, espacés d'une seconde par défaut, avec `claim_id` comme clé Kafka. L'événement utilise un horodatage UTC de création.

Le contrat publié ne contient que les champs métier nécessaires. `fraud_label` et `approved_amount` sont volontairement exclus. Chaque envoi est compté comme réussi seulement après le callback de confirmation du broker. Une erreur de ligne ou de livraison est signalée, comptabilisée, et le producteur est fermé avec `flush`.

Le client est `confluent-kafka`, qui fournit un client Kafka Python compatible avec des brokers Apache Kafka et prend en charge Windows. Il évite également le conflit de nom entre le paquet `kafka-python` et le paquet local `kafka` de ce dépôt. Voir la [documentation officielle du client Python Confluent](https://docs.confluent.io/kafka-clients/python/current/index.html).

## Installation et lancement

Depuis la racine du dépôt, sous Windows / PowerShell :

```powershell
python -m pip install -r requirements-kafka.txt
python -m kafka.producers.claims_producer
python -m kafka.producers.claims_producer --limit 100 --delay 1
python -m kafka.producers.claims_producer --limit 5 --delay 0 --broker localhost:9092 --topic insurance-claims
```

Options disponibles : `--file`, `--broker`, `--topic`, `--limit`, `--delay`, `--delivery-timeout`. Sans `--limit`, toutes les lignes sont traitées au rythme configuré. Les tests utilisent un faux producteur et ne se connectent pas à Kafka :

```powershell
python -m pytest tests/test_kafka_producer.py -v
```

Une vérification manuelle de réception peut utiliser le consommateur console Kafka depuis le conteneur :

```powershell
docker exec fraud-kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic insurance-claims --from-beginning --max-messages 5
```
