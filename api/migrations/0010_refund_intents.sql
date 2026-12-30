-- Stage 7: Test Mode refund proposals and human confirmations (FA-16, reconciliation 6.5).
-- Nothing here sends a refund: sending is locked in code until LC-7 and the owner's approval.
-- One refund per payment, with one retry-safe key. No earlier table, rule or row changes.

CREATE TABLE merchant_refund_intents (
    intent_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    environment text NOT NULL CHECK (environment = 'test'),
    account_fingerprint char(64) NOT NULL,
    order_id text NOT NULL,
    payment_id text NOT NULL,
    amount bigint NOT NULL CHECK (amount > 0),
    currency char(3) NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    idempotency_key char(40) NOT NULL CHECK (idempotency_key ~ '^[0-9a-f]{40}$'),
    state text NOT NULL CHECK (state IN ('proposed', 'expired', 'confirmed', 'sent', 'processed', 'failed',
                                         'unknown')),
    proposed_by text NOT NULL CHECK (proposed_by ~ '^[A-Za-z0-9._ -]{1,64}$'),
    proposed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    confirm_token uuid NOT NULL UNIQUE,
    confirm_by timestamptz NOT NULL,
    confirmed_by text CHECK (confirmed_by IS NULL OR confirmed_by ~ '^[A-Za-z0-9._ -]{1,64}$'),
    confirmed_at timestamptz,
    CHECK ((state IN ('proposed', 'expired')) = (confirmed_at IS NULL)),
    FOREIGN KEY (environment, account_fingerprint, payment_id)
        REFERENCES test_mode_entity_states (environment, account_fingerprint, payment_id),
    FOREIGN KEY (environment, account_fingerprint, order_id)
        REFERENCES merchant_orders (environment, account_fingerprint, order_id)
);

-- At most one refund per payment that is not expired or failed, and the same key always.
CREATE UNIQUE INDEX merchant_refund_intents_one_open
    ON merchant_refund_intents (environment, account_fingerprint, payment_id)
    WHERE state NOT IN ('expired', 'failed');

CREATE TABLE merchant_refund_events (
    event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    intent_id bigint NOT NULL REFERENCES merchant_refund_intents (intent_id),
    from_state text,
    to_state text NOT NULL,
    actor text NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TRIGGER merchant_refund_events_append_only
BEFORE UPDATE OR DELETE ON merchant_refund_events
FOR EACH ROW EXECUTE FUNCTION reject_merchant_append_only_change();

CREATE TRIGGER merchant_refund_intents_no_delete
BEFORE DELETE ON merchant_refund_intents
FOR EACH ROW EXECUTE FUNCTION reject_merchant_append_only_change();

-- The money facts never change, and the state only moves along the lifecycle.
CREATE FUNCTION protect_merchant_refund_intent()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF (NEW.environment, NEW.account_fingerprint, NEW.order_id, NEW.payment_id, NEW.amount, NEW.currency,
        NEW.idempotency_key, NEW.proposed_by, NEW.proposed_at, NEW.confirm_token, NEW.confirm_by)
       IS DISTINCT FROM
       (OLD.environment, OLD.account_fingerprint, OLD.order_id, OLD.payment_id, OLD.amount, OLD.currency,
        OLD.idempotency_key, OLD.proposed_by, OLD.proposed_at, OLD.confirm_token, OLD.confirm_by) THEN
        RAISE EXCEPTION 'a refund''s amount, payment and key never change';
    END IF;
    IF NEW.state <> OLD.state AND NOT (
        (OLD.state = 'proposed' AND NEW.state IN ('confirmed', 'expired'))
        OR (OLD.state = 'confirmed' AND NEW.state = 'sent')
        OR (OLD.state = 'sent' AND NEW.state IN ('processed', 'failed', 'unknown'))
        OR (OLD.state = 'unknown' AND NEW.state IN ('processed', 'failed'))
    ) THEN
        RAISE EXCEPTION 'a refund cannot move from % to %', OLD.state, NEW.state;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER merchant_refund_intents_protect
BEFORE UPDATE ON merchant_refund_intents
FOR EACH ROW EXECUTE FUNCTION protect_merchant_refund_intent();
