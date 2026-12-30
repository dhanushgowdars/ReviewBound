-- Stage 5: the live review desk (FA-10 to FA-15, D-018). Test Mode integration data only (D-021).
-- Value cutoffs per currency, short case locks, extra-review overrides and decisions. No money
-- moves here, and no earlier table, rule or row changes.

-- The merchant's value cutoffs, one row per currency, in that currency's minor units.
CREATE TABLE merchant_value_cutoffs (
    environment text NOT NULL CHECK (environment = 'test'),
    account_fingerprint char(64) NOT NULL CHECK (account_fingerprint ~ '^[0-9a-f]{64}$'),
    currency char(3) NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    medium_from bigint NOT NULL CHECK (medium_from >= 0),
    high_from bigint NOT NULL CHECK (high_from >= medium_from AND high_from <= 1000000000000),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (environment, account_fingerprint, currency)
);

-- One lock per order at most. It pins the facts the reviewer opened: a decision on any other
-- version or payment status is refused. A lock is renewed only by its holder, with its token,
-- before it ends, and never past its longest life.
CREATE TABLE merchant_case_locks (
    environment text NOT NULL,
    account_fingerprint char(64) NOT NULL,
    order_id text NOT NULL,
    lock_token uuid NOT NULL UNIQUE,
    reviewer text NOT NULL CHECK (reviewer ~ '^[A-Za-z0-9._ -]{1,64}$'),
    order_version integer NOT NULL,
    payment_id text,
    payment_status text CHECK (payment_status IN ('authorized', 'captured', 'failed')),
    opened_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL,
    longest_until timestamptz NOT NULL,
    CHECK (opened_at < expires_at AND expires_at <= longest_until),
    PRIMARY KEY (environment, account_fingerprint, order_id),
    FOREIGN KEY (environment, account_fingerprint, order_id, order_version)
        REFERENCES merchant_order_versions (environment, account_fingerprint, order_id, version)
);

-- An extra review of an order that did not fit in the minutes given. Counted apart.
CREATE TABLE merchant_review_overrides (
    override_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    environment text NOT NULL,
    account_fingerprint char(64) NOT NULL,
    order_id text NOT NULL,
    order_version integer NOT NULL,
    reviewer text NOT NULL CHECK (reviewer ~ '^[A-Za-z0-9._ -]{1,64}$'),
    reason text NOT NULL CHECK (btrim(reason) <> '' AND char_length(reason) <= 500),
    minutes_available numeric NOT NULL CHECK (minutes_available >= 0 AND minutes_available <= 1440),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (environment, account_fingerprint, order_id, order_version)
        REFERENCES merchant_order_versions (environment, account_fingerprint, order_id, version)
);

CREATE TABLE merchant_review_decisions (
    decision_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    environment text NOT NULL,
    account_fingerprint char(64) NOT NULL,
    order_id text NOT NULL,
    order_version integer NOT NULL,
    payment_id text,
    payment_status text NOT NULL CHECK (payment_status IN ('authorized', 'captured')),
    fulfilment_state text CHECK (fulfilment_state IN ('not_dispatched', 'dispatched', 'delivered')),
    action text NOT NULL CHECK (action IN ('release', 'verify', 'hold', 'hold_dispatch', 'cancel',
                                           'record_evidence', 'contact_customer')),
    reason text NOT NULL CHECK (btrim(reason) <> '' AND char_length(reason) <= 500),
    reviewer text NOT NULL CHECK (reviewer ~ '^[A-Za-z0-9._ -]{1,64}$'),
    lock_token uuid NOT NULL UNIQUE,
    band text NOT NULL CHECK (band IN ('strong', 'some', 'none_found')),
    rules_version text NOT NULL,
    critical_problems text[] NOT NULL,
    opened_at timestamptz NOT NULL,
    decided_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (opened_at <= decided_at),
    -- The database's own copy of the rule: release waits until the data problems are resolved.
    CHECK (action <> 'release' OR cardinality(critical_problems) = 0),
    FOREIGN KEY (environment, account_fingerprint, order_id, order_version)
        REFERENCES merchant_order_versions (environment, account_fingerprint, order_id, version)
);

CREATE INDEX merchant_review_decisions_by_merchant
    ON merchant_review_decisions (environment, account_fingerprint, decided_at);

CREATE TRIGGER merchant_review_overrides_append_only
BEFORE UPDATE OR DELETE ON merchant_review_overrides
FOR EACH ROW EXECUTE FUNCTION reject_merchant_append_only_change();

CREATE TRIGGER merchant_review_decisions_append_only
BEFORE UPDATE OR DELETE ON merchant_review_decisions
FOR EACH ROW EXECUTE FUNCTION reject_merchant_append_only_change();

-- A lock keeps its order, holder and facts. Only its end may move, later, within its longest life.
CREATE FUNCTION protect_merchant_case_lock()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF (NEW.environment, NEW.account_fingerprint, NEW.order_id, NEW.lock_token, NEW.reviewer,
        NEW.order_version, NEW.payment_id, NEW.payment_status, NEW.opened_at, NEW.longest_until)
       IS DISTINCT FROM
       (OLD.environment, OLD.account_fingerprint, OLD.order_id, OLD.lock_token, OLD.reviewer,
        OLD.order_version, OLD.payment_id, OLD.payment_status, OLD.opened_at, OLD.longest_until) THEN
        RAISE EXCEPTION 'a case lock can only be renewed';
    END IF;
    IF NEW.expires_at < OLD.expires_at THEN
        RAISE EXCEPTION 'a case lock can only be renewed';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER merchant_case_locks_protect
BEFORE UPDATE ON merchant_case_locks
FOR EACH ROW EXECUTE FUNCTION protect_merchant_case_lock();
