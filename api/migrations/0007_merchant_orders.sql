-- Stage 3: merchant orders under the merchant data contract, version 1 (FA-06, FA-07), and TB-5.
-- Orders are Test Mode integration data (D-021). Nothing here scores, ranks or acts on a payment,
-- and no historical, synthetic-demo or Test Mode table changes, apart from the TB-5 rule below.

CREATE TABLE merchant_orders (
    environment text NOT NULL CHECK (environment = 'test'),
    account_fingerprint char(64) NOT NULL CHECK (account_fingerprint ~ '^[0-9a-f]{64}$'),
    order_id text NOT NULL CHECK (order_id ~ '^order_[A-Za-z0-9]{1,64}$'),
    current_version integer NOT NULL CHECK (current_version >= 1),
    registered_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    row_version bigint NOT NULL DEFAULT 0 CHECK (row_version >= 0),
    PRIMARY KEY (environment, account_fingerprint, order_id)
);

-- Every version the merchant sent, kept for good. Version numbers count arrivals. The current
-- version is the one with the latest merchant updated_at, so a late older update is kept
-- without replacing newer facts.
CREATE TABLE merchant_order_versions (
    environment text NOT NULL,
    account_fingerprint char(64) NOT NULL,
    order_id text NOT NULL,
    version integer NOT NULL CHECK (version >= 1),
    contract_version text NOT NULL CHECK (contract_version = 'merchant-order-v1'),
    facts_updated_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    payload jsonb NOT NULL CHECK (
        jsonb_typeof(payload) = 'object'
        AND payload->>'order_id' = order_id
        AND payload->>'contract_version' = contract_version
        AND octet_length(payload::text) <= 65536
    ),
    payload_sha256 char(64) NOT NULL CHECK (payload_sha256 ~ '^[0-9a-f]{64}$'),
    became_current boolean NOT NULL,
    PRIMARY KEY (environment, account_fingerprint, order_id, version),
    UNIQUE (environment, account_fingerprint, order_id, payload_sha256),
    FOREIGN KEY (environment, account_fingerprint, order_id)
        REFERENCES merchant_orders (environment, account_fingerprint, order_id)
);

-- Two different versions may not claim the same merchant time: which one is newer is unknown.
CREATE UNIQUE INDEX merchant_order_versions_one_per_time
    ON merchant_order_versions (environment, account_fingerprint, order_id, facts_updated_at);

ALTER TABLE merchant_orders ADD CONSTRAINT merchant_orders_current_version_exists
    FOREIGN KEY (environment, account_fingerprint, order_id, current_version)
    REFERENCES merchant_order_versions (environment, account_fingerprint, order_id, version)
    DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE merchant_order_audit_events (
    audit_event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    environment text NOT NULL,
    account_fingerprint char(64) NOT NULL,
    order_id text NOT NULL,
    version integer NOT NULL,
    event_type text NOT NULL CHECK (
        event_type IN ('order_registered', 'order_version_added', 'order_version_late')
    ),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (environment, account_fingerprint, order_id, version)
        REFERENCES merchant_order_versions (environment, account_fingerprint, order_id, version)
);

CREATE FUNCTION reject_merchant_append_only_change()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
END;
$$;

CREATE TRIGGER merchant_order_versions_append_only
BEFORE UPDATE OR DELETE ON merchant_order_versions
FOR EACH ROW EXECUTE FUNCTION reject_merchant_append_only_change();

CREATE TRIGGER merchant_order_audit_events_append_only
BEFORE UPDATE OR DELETE ON merchant_order_audit_events
FOR EACH ROW EXECUTE FUNCTION reject_merchant_append_only_change();

CREATE TRIGGER merchant_orders_no_delete
BEFORE DELETE ON merchant_orders
FOR EACH ROW EXECUTE FUNCTION reject_merchant_append_only_change();

-- The order row may only move to a newer version, and only to one with later merchant facts.
CREATE FUNCTION protect_merchant_order()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    old_time timestamptz;
    new_time timestamptz;
BEGIN
    IF (NEW.environment, NEW.account_fingerprint, NEW.order_id, NEW.registered_at)
       IS DISTINCT FROM (OLD.environment, OLD.account_fingerprint, OLD.order_id, OLD.registered_at) THEN
        RAISE EXCEPTION 'merchant order identity is immutable';
    END IF;
    IF NEW.current_version = OLD.current_version THEN
        RETURN NEW;
    END IF;
    SELECT facts_updated_at INTO old_time FROM merchant_order_versions
     WHERE (environment, account_fingerprint, order_id, version)
         = (OLD.environment, OLD.account_fingerprint, OLD.order_id, OLD.current_version);
    SELECT facts_updated_at INTO new_time FROM merchant_order_versions
     WHERE (environment, account_fingerprint, order_id, version)
         = (NEW.environment, NEW.account_fingerprint, NEW.order_id, NEW.current_version);
    IF new_time IS NULL OR NOT new_time > old_time OR NEW.current_version < OLD.current_version THEN
        RAISE EXCEPTION 'the current order version may only move to later merchant facts';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER merchant_orders_protect
BEFORE UPDATE ON merchant_orders
FOR EACH ROW EXECUTE FUNCTION protect_merchant_order();

-- TB-5: a synthetic demo run may not complete without any case. The service already refused
-- it. Existing rows are not touched: the rule runs only when a run moves to completed.
CREATE OR REPLACE FUNCTION require_finished_demo_review()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM case_recommendations WHERE replay_id = NEW.replay_id) THEN
        RAISE EXCEPTION 'a synthetic demo needs at least one case to complete';
    END IF;
    IF EXISTS (
        SELECT 1
          FROM case_recommendations cr
          LEFT JOIN outcome_reveals rev
            ON rev.replay_id = cr.replay_id AND rev.recommendation_id = cr.recommendation_id
         WHERE cr.replay_id = NEW.replay_id AND rev.reveal_id IS NULL
    ) THEN
        -- A reveal cannot exist without its decision, so checking reveals covers both.
        RAISE EXCEPTION 'a synthetic demo needs both decisions and both reveals to complete';
    END IF;
    RETURN NEW;
END;
$$;
