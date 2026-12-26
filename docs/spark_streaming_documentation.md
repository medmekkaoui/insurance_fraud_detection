# Ingestion Spark Structured Streaming vers Bronze

Cette étape lit les valeurs du topic Kafka `insurance-claims` et les ajoute à une table Delta brute sous `data/bronze/claims_stream`. Bronze conserve le JSON reçu et les métadonnées Kafka (clé, topic, partition, offset et horodatage). Le parsing métier et les traitements Silver ne font pas partie de cette étape.

Le job démarre par défaut en local (`local[*]`), consomme depuis `earliest` pour un nouveau checkpoint et traite au plus 1 000 offsets par déclenchement, toutes les 10 secondes. Le checkpoint persiste les offsets traités : après un redémarrage avec le même checkpoint, Spark reprend à partir de son état. Les valeurs `startingOffsets` ne s'appliquent qu'à un nouveau checkpoint.

## Prérequis et lancement

Java compatible avec Spark 4, Python 3.11 ou ultérieur, Kafka accessible depuis l'environnement Spark et accès en écriture au chemin de sortie et au checkpoint sont nécessaires. Les versions Spark 4.0.1 et Delta Lake 4.0.1 sont appariées selon la [matrice officielle de compatibilité Delta](https://docs.delta.io/releases/). Le connecteur Kafka est résolu via les packages Spark `spark-sql-kafka-0-10` correspondants, comme décrit dans le [guide officiel d'intégration Spark et Kafka](https://spark.apache.org/docs/latest/streaming/structured-streaming-kafka-integration.html).

Depuis la racine du dépôt :

```powershell
python -m pip install -r requirements-spark.txt
python -m spark.streaming.claims_stream
```

Pour drainer les messages actuellement disponibles puis quitter :

```powershell
python -m spark.streaming.claims_stream --once
```

Options principales : `--broker`, `--topic`, `--output`, `--checkpoint`, `--starting-offsets earliest|latest`, `--trigger`, `--max-offsets-per-trigger` et `--master`. Ne supprimez pas le checkpoint pour relancer une requête existante : une nouvelle lecture pourrait retraiter des offsets. Le mode `--once` reprend lui aussi au checkpoint s'il existe.

La destination par défaut est un chemin Delta local pour le développement Windows. Le branchement au stockage objet MinIO/S3 sera une configuration distincte, car il nécessite les paramètres S3A et dépendances Hadoop adaptés à la distribution Spark déployée.
