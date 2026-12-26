# Préparer Java et lancer une étape Spark sous Windows

Le lanceur `scripts/run_spark_step.ps1` sélectionne automatiquement un JDK 17 ou 21 installé, configure Java et Python pour le processus courant, puis lance l'étape choisie. Il accepte `bronze`, `silver` et `gold`, avec une vérification que la table amont existe avant Silver ou Gold.

```powershell
.\scripts\run_spark_step.ps1 -Step bronze
.\scripts\run_spark_step.ps1 -Step silver
.\scripts\run_spark_step.ps1 -Step gold
```

Le JDK 17 a été détecté à `C:\Program Files\Java\jdk-17`, et il est compatible avec cette installation Spark/Hadoop. Le lanceur sélectionne automatiquement ce JDK dans les répertoires Windows courants.

Si le JDK est installé dans un répertoire personnalisé, passe son dossier racine explicitement :

```powershell
.\scripts\run_spark_step.ps1 -Step bronze -JavaHome 'C:\chemin\vers\jdk-21'
```

La commande `java -version` peut confirmer le JDK sélectionné dans le terminal. Pour un flux continu, utilise directement les commandes des guides de chaque job après avoir activé le JDK compatible.
