# Silo object storage for the Delta Lakehouse

Spark writes Delta tables to the Silo bucket `insurance-fraud-data` through its local S3 API (`http://localhost:9000`). The project loads `MINIO_ROOT_USER` and `MINIO_ROOT_PASSWORD` from `.env`; keep that file private. The Hadoop S3A connector version is pinned to Hadoop 3.4.1 to match the Hadoop runtime bundled with the installed Spark 4.0.1.

The launcher uses `spark-submit` to resolve the Delta, Kafka (Bronze only), and Hadoop S3A JARs from `https://repo.maven.apache.org/maven2/` into `.tools/ivy` before starting the Python job. The machine must allow Java to make HTTPS requests to Maven Central for this initial download. If startup reports unresolved Maven dependencies or `ClassNotFoundException` for `DeltaSparkSessionExtension` or `S3AFileSystem`, the lakehouse step has not run. Pass `-MavenRepository` to the launcher if your network provides a Maven mirror.

The first migration copies any existing local Delta tables into the bucket and skips destinations that already contain a Delta log. It does not delete local data or replace objects in the bucket:

```powershell
.\scripts\run_spark_step.ps1 -Step migrate
```

Then run the lakehouse stages against Silo:

```powershell
.\scripts\run_spark_step.ps1 -Step bronze
.\scripts\run_spark_step.ps1 -Step silver
.\scripts\run_spark_step.ps1 -Step gold
```

Streaming checkpoints stay under `data/` on the local machine. Keep using this project folder and these checkpoint paths between runs so Spark can resume from the recorded Kafka and Bronze offsets. Bronze and Silver checkpoint files must not be deleted while reusing their Delta tables.

To use a different bucket or S3 endpoint, pass `-StorageRoot 's3a://bucket-name'` and set `SILO_ENDPOINT` in the environment. For this local single-driver setup, do not run concurrent Spark drivers writing to the same Delta table. Delta's S3 single-cluster transaction mode requires all writers to that table to share one driver.
