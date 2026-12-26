# Prerequis Windows pour Spark et Hadoop

Le JDK 17/21 est nécessaire pour cette configuration Spark 4.0.1. Le journal de démarrage partagé montre que le JDK est désormais sélectionné et que les connecteurs Spark se chargent.

L'erreur actuelle concerne le prérequis Windows de Hadoop : il faut un fichier `winutils.exe` sous `HADOOP_HOME\bin`. Le runtime Hadoop chargé par PySpark est en version 3.4.1. La documentation Apache décrit l'exigence de `HADOOP_HOME\bin\winutils.exe` et précise que l'ASF ne publie pas elle-même de binaire Windows Hadoop prêt à l'emploi ([WindowsProblems — Apache Hadoop](https://cwiki.apache.org/confluence/display/HADOOP2/WindowsProblems)).

N'utilise pas un `winutils.exe` téléchargé depuis une source inconnue. Installe une distribution Windows Hadoop de provenance vérifiable et compatible avec Hadoop 3.4.1, ou exécute Spark dans un environnement Linux (par exemple WSL) qui ne dépend pas de `winutils.exe` Windows. L'emplacement choisi doit contenir `bin\winutils.exe`.

Quand cette distribution est installée, le lanceur peut la recevoir explicitement :

```powershell
.\scripts\run_spark_step.ps1 -Step bronze -HadoopHome 'C:\chemin\vers\hadoop'
.\scripts\run_spark_step.ps1 -Step silver -HadoopHome 'C:\chemin\vers\hadoop'
```

Pour ce dépôt, l'archive native Hadoop 3.4.1 provient de la release GitHub `zehelh/winutils`. Cette release décrit un build Windows basé sur Apache Hadoop 3.4.1, réalisé par GitHub Actions avec Temurin 17. Le SHA-256 de l'archive fourni par l'API GitHub (`aa8098a433e6d63b865074468aa2da1aa9329ef33c9e9af799037f382ce50b82`) a été vérifié avant extraction. Les fichiers `winutils.exe`, `hadoop.dll` et `hdfs.dll` sont conservés dans `.tools/hadoop-3.4.1/bin/`. Le dossier `.tools/` est ignoré par Git. Il s'agit d'un binaire tiers, pas d'une distribution Apache officielle; la provenance et les détails de build figurent sur la [page des releases](https://github.com/zehelh/winutils/releases/tag/hadoop-3.4.1).

Le lanceur vérifie `HADOOP_HOME\bin\winutils.exe` et `hadoop.dll`, puis ajoute `HADOOP_HOME\bin` au `PATH` pour que le runtime Java puisse charger la bibliothèque native.

## Reprise après expiration des messages Kafka

Si Spark indique que des offsets ne sont plus disponibles, n'efface pas le checkpoint existant. Celui-ci conserve la plage demandée par l'essai précédent. Le topic doit d'abord recevoir de nouveaux messages; pour un petit lot de démonstration, republie cinq lignes synthétiques :

```powershell
python -m kafka.producers.claims_producer --limit 5 --delay 0
```

Puis démarre Bronze avec un checkpoint neuf, tout en gardant l'ancien pour diagnostic :

```powershell
.\scripts\run_spark_step.ps1 -Step bronze -BronzeCheckpoint 'data\bronze\_checkpoints\claims_stream_recovery' -StartingOffsets earliest
```

Attends la fin du mode `--once`, vérifie `data\bronze\claims_stream\_delta_log`, puis démarre Silver. `--starting-offsets` ne s'applique qu'avec un checkpoint neuf.
