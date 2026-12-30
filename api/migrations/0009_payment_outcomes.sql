-- Stage 5: later outcomes of merchant payments (FA-30, reconciliation 6.6). Test Mode integration
-- data only (D-021). One append-only record per change; the latest is the current outcome, and a
-- payment with none is "unknown", never "legitimate". No earlier table, rule or row changes.

CREATE TABLE merchant_payment_outcomes (
    outcome_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    environment text NOT NULL,
    account_fingerprint char(64) NOT NULL,
    payment_id text NOT NULL,
    outcome text NOT NULL CHECK (outcome IN ('fraud_dispute', 'other_dispute', 'dispute_won', 'dispute_lost',
                                             'dispute_closed', 'no_dispute_120_days')),
    previous_outcome text NOT NULL CHECK (previous_outcome IN ('unknown', 'fraud_dispute', 'other_dispute',
                                                               'no_dispute_120_days')),
    source text NOT NULL CHECK (source IN ('test_mode_sample', 'synthetic_demo', 'merchant_entry')),
    reason_code text CHECK (reason_code IS NULL OR reason_code ~ '^[a-z0-9_]{1,64}$'),
    recorded_by text NOT NULL CHECK (recorded_by ~ '^[A-Za-z0-9._ -]{1,64}$'),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    -- The database's own copy of the order of outcomes. A final state has no successor.
    CHECK (
        (previous_outcome = 'unknown' AND outcome IN ('fraud_dispute', 'other_dispute', 'no_dispute_120_days'))
        OR (previous_outcome = 'no_dispute_120_days' AND outcome IN ('fraud_dispute', 'other_dispute'))
        OR (previous_outcome IN ('fraud_dispute', 'other_dispute')
            AND outcome IN ('dispute_won', 'dispute_lost', 'dispute_closed'))
    ),
    FOREIGN KEY (environment, account_fingerprint, payment_id)
        REFERENCES test_mode_entity_states (environment, account_fingerprint, payment_id)
);

-- Only one record may follow each state of a payment, so two writers cannot both move it.
CREATE UNIQUE INDEX merchant_payment_outcomes_one_step
    ON merchant_payment_outcomes (environment, account_fingerprint, payment_id, previous_outcome);

CREATE TRIGGER merchant_payment_outcomes_append_only
BEFORE UPDATE OR DELETE ON merchant_payment_outcomes
FOR EACH ROW EXECUTE FUNCTION reject_merchant_append_only_change();
