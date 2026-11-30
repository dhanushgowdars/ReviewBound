CREATE TABLE test_mode_receipts (
    receipt_id uuid PRIMARY KEY,
    environment text NOT NULL CHECK (environment = 'test'),
    evidence_source text NOT NULL CHECK (
        evidence_source IN ('local_fixture', 'provider_test_mode')
    ),
    account_fingerprint char(64) NOT NULL CHECK (
        account_fingerprint ~ '^[0-9a-f]{64}$'
    ),
    event_id text NOT NULL CHECK (btrim(event_id) <> '' AND length(event_id) <= 255),
    raw_body_sha256 char(64) NOT NULL CHECK (raw_body_sha256 ~ '^[0-9a-f]{64}$'),
    event_type text NOT NULL CHECK (
        event_type IN ('payment.authorized', 'payment.captured', 'payment.failed')
    ),
    order_id text CHECK (order_id IS NULL OR (btrim(order_id) <> '' AND length(order_id) <= 255)),
    payment_id text NOT NULL CHECK (btrim(payment_id) <> '' AND length(payment_id) <= 255),
    entity_status text NOT NULL CHECK (entity_status IN ('authorized', 'captured', 'failed')),
    amount bigint CHECK (amount IS NULL OR amount >= 0),
    currency text CHECK (currency IS NULL OR currency ~ '^[A-Z]{3}$'),
    provider_event_created_at timestamptz,
    provider_entity_created_at timestamptz,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    processing_state text NOT NULL DEFAULT 'received' CHECK (
        processing_state IN (
            'received', 'processing', 'applied', 'evaluated_no_change',
            'unresolved_retryable', 'unresolved_terminal'
        )
    ),
    attempt_count smallint NOT NULL DEFAULT 0 CHECK (attempt_count BETWEEN 0 AND 5),
    next_attempt_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    lease_token uuid,
    lease_expires_at timestamptz,
    last_error_code text CHECK (
        last_error_code IS NULL OR last_error_code ~ '^[a-z0-9_]{1,64}$'
    ),
    row_version bigint NOT NULL DEFAULT 0 CHECK (row_version >= 0),
    UNIQUE (environment, account_fingerprint, event_id),
    CONSTRAINT test_mode_receipt_lease_shape CHECK (
        (processing_state = 'processing' AND lease_token IS NOT NULL AND lease_expires_at IS NOT NULL)
        OR (processing_state <> 'processing' AND lease_token IS NULL AND lease_expires_at IS NULL)
    )
);

CREATE INDEX test_mode_receipts_due_idx
    ON test_mode_receipts (next_attempt_at, received_at, receipt_id)
    WHERE processing_state IN ('received', 'unresolved_retryable', 'processing');

CREATE TABLE test_mode_entity_states (
    environment text NOT NULL CHECK (environment = 'test'),
    account_fingerprint char(64) NOT NULL CHECK (
        account_fingerprint ~ '^[0-9a-f]{64}$'
    ),
    payment_id text NOT NULL CHECK (btrim(payment_id) <> ''),
    order_id text,
    status text NOT NULL CHECK (status IN ('authorized', 'captured', 'failed')),
    amount bigint CHECK (amount IS NULL OR amount >= 0),
    currency text CHECK (currency IS NULL OR currency ~ '^[A-Z]{3}$'),
    source_event_id text NOT NULL,
    source_time timestamptz,
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    row_version bigint NOT NULL DEFAULT 0 CHECK (row_version >= 0),
    PRIMARY KEY (environment, account_fingerprint, payment_id)
);

CREATE TABLE test_mode_audit_events (
    audit_event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    receipt_id uuid,
    event_type text NOT NULL CHECK (btrim(event_type) <> ''),
    reason_code text CHECK (reason_code IS NULL OR reason_code ~ '^[a-z0-9_]{1,64}$'),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (receipt_id) REFERENCES test_mode_receipts (receipt_id)
);

CREATE TABLE test_mode_notes (
    note_id uuid PRIMARY KEY,
    environment text NOT NULL CHECK (environment = 'test'),
    account_fingerprint char(64) NOT NULL CHECK (
        account_fingerprint ~ '^[0-9a-f]{64}$'
    ),
    payment_id text NOT NULL CHECK (btrim(payment_id) <> ''),
    note_text text NOT NULL CHECK (btrim(note_text) <> '' AND length(note_text) <= 4000),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE test_mode_note_idempotency (
    idempotency_id uuid PRIMARY KEY,
    environment text NOT NULL CHECK (environment = 'test'),
    account_fingerprint char(64) NOT NULL CHECK (
        account_fingerprint ~ '^[0-9a-f]{64}$'
    ),
    idempotency_key text NOT NULL CHECK (
        btrim(idempotency_key) <> '' AND length(idempotency_key) <= 255
    ),
    payload_sha256 char(64) NOT NULL CHECK (payload_sha256 ~ '^[0-9a-f]{64}$'),
    note_id uuid NOT NULL UNIQUE REFERENCES test_mode_notes (note_id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (environment, account_fingerprint, idempotency_key)
);

CREATE FUNCTION reject_test_mode_append_only_change()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
END;
$$;

CREATE TRIGGER test_mode_notes_append_only
BEFORE UPDATE OR DELETE ON test_mode_notes
FOR EACH ROW EXECUTE FUNCTION reject_test_mode_append_only_change();

CREATE TRIGGER test_mode_note_idempotency_append_only
BEFORE UPDATE OR DELETE ON test_mode_note_idempotency
FOR EACH ROW EXECUTE FUNCTION reject_test_mode_append_only_change();

CREATE TRIGGER test_mode_audit_events_append_only
BEFORE UPDATE OR DELETE ON test_mode_audit_events
FOR EACH ROW EXECUTE FUNCTION reject_test_mode_append_only_change();
