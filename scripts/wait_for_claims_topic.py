"""Wait until Debezium has written at least one record to the claims topic."""

from __future__ import annotations

import argparse
import os
import sys
import time


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", default="claims-cdc.insurance.claims")
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    try:
        from confluent_kafka import Consumer, TopicPartition
        broker = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
        consumer = Consumer({
            "bootstrap.servers": broker,
            "group.id": "claims-topic-readiness-check",
            "enable.auto.commit": False,
            "auto.offset.reset": "earliest",
        })
        try:
            deadline = time.monotonic() + args.timeout
            while time.monotonic() < deadline:
                metadata = consumer.list_topics(args.topic, timeout=5)
                topic = metadata.topics.get(args.topic)
                if topic and not topic.error:
                    for partition_id in topic.partitions:
                        low, high = consumer.get_watermark_offsets(
                            TopicPartition(args.topic, partition_id), timeout=5
                        )
                        if high > low:
                            print(f"Topic CDC prêt : {args.topic}")
                            return 0
                time.sleep(2)
            raise TimeoutError(f"No CDC records appeared in {args.topic} within {args.timeout}s")
        finally:
            consumer.close()
    except Exception as exc:
        print(f"Topic CDC non prêt : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
