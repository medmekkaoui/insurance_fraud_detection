#!/usr/bin/env bash
set -euo pipefail

python -c 'import json, os; path=os.environ["AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE"]; os.makedirs(os.path.dirname(path), exist_ok=True); data={"admin": os.environ["AIRFLOW_WEB_PASSWORD"]}; open(path, "w", encoding="utf-8").write(json.dumps(data)) if not os.path.exists(path) else None'
exec airflow standalone
