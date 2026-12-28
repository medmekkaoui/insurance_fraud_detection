FROM apache/airflow:3.4.1-python3.12

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates ca-certificates-java which openjdk-21-jdk-headless \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*

USER airflow
RUN pip install --no-cache-dir \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.12.txt" \
    pyspark==4.0.1 \
    delta-spark==4.0.1 \
    great_expectations==1.25.0 \
    mlflow==3.19.0 \
    'confluent-kafka>=2.6,<3' \
    'psycopg[binary]>=3.2,<4'
