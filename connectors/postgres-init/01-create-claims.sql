CREATE SCHEMA IF NOT EXISTS insurance;

CREATE TABLE IF NOT EXISTS insurance.claims (
    claim_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    policy_id TEXT NOT NULL,
    incident_date DATE NOT NULL,
    claim_date DATE NOT NULL,
    incident_type TEXT NOT NULL,
    claim_amount DOUBLE PRECISION NOT NULL,
    vehicle_age INTEGER NOT NULL,
    vehicle_type TEXT NOT NULL,
    region TEXT NOT NULL,
    policy_type TEXT NOT NULL,
    coverage_amount DOUBLE PRECISION NOT NULL,
    previous_claims INTEGER NOT NULL,
    customer_age INTEGER NOT NULL,
    policy_tenure_months INTEGER NOT NULL,
    days_between_incident_and_claim INTEGER NOT NULL,
    police_report_available BOOLEAN NOT NULL,
    witness_count INTEGER NOT NULL,
    claim_channel TEXT NOT NULL,
    claim_hour INTEGER NOT NULL
);

ALTER TABLE insurance.claims REPLICA IDENTITY FULL;
