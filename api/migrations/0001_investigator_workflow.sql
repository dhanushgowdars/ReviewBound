CREATE TABLE replay_runs (
    replay_id uuid PRIMARY KEY,
    replay_key text NOT NULL UNIQUE CHECK (btrim(replay_key) <> ''),
    replay_kind text NOT NULL,
    declared_start_day integer NOT NULL,
    declared_end_day integer NOT NULL,
    expected_day_count integer NOT NULL,
    expected_event_count integer NOT NULL,
    expected_scored_row_count integer NOT NULL,
    intake_sealed boolean NOT NULL DEFAULT false,
    playback_cursor integer NOT NULL DEFAULT 0,
    replay_state text NOT NULL DEFAULT 'preparing',
    source_run_id text NOT NULL CHECK (btrim(source_run_id) <> ''),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    sealed_at timestamptz,
    completed_at timestamptz,
    CONSTRAINT replay_kind_valid CHECK (replay_kind IN ('smoke', 'full')),
    CONSTRAINT replay_state_valid CHECK (
        replay_state IN ('preparing', 'active', 'completed')
    ),
    CONSTRAINT replay_positive_counts CHECK (
        expected_day_count > 0
        AND expected_event_count > 0
        AND expected_scored_row_count > 0
    ),
    CONSTRAINT replay_day_count_matches_bounds CHECK (
        expected_day_count = declared_end_day - declared_start_day + 1
    ),
    CONSTRAINT replay_smoke_contract CHECK (
        replay_kind <> 'smoke'
        OR (
            declared_start_day BETWEEN 102 AND 140
            AND declared_end_day BETWEEN declared_start_day AND 140
            AND expected_day_count < 39
        )
    ),
    CONSTRAINT replay_full_contract CHECK (
        replay_kind <> 'full'
        OR (
            declared_start_day = 102
            AND declared_end_day = 140
            AND expected_day_count = 39
            AND expected_event_count = 115790
            AND expected_scored_row_count = 115790
        )
    ),
    CONSTRAINT replay_cursor_range CHECK (
        playback_cursor BETWEEN 0 AND expected_event_count
    ),
    CONSTRAINT replay_sealed_timestamp CHECK (
        (NOT intake_sealed AND sealed_at IS NULL)
        OR (intake_sealed AND sealed_at IS NOT NULL)
    ),
    CONSTRAINT replay_completed_timestamp CHECK (
        (replay_state <> 'completed' AND completed_at IS NULL)
        OR (replay_state = 'completed' AND completed_at IS NOT NULL)
    ),
    UNIQUE (replay_id, replay_key)
);

CREATE TABLE replay_transactions (
    replay_id uuid NOT NULL,
    transaction_id bigint NOT NULL,
    event_ordinal integer NOT NULL CHECK (event_ordinal > 0),
    transaction_dt bigint NOT NULL CHECK (transaction_dt >= 0),
    relative_day integer NOT NULL CHECK (relative_day BETWEEN 102 AND 140),
    permitted_facts jsonb NOT NULL CHECK (jsonb_typeof(permitted_facts) = 'object'),
    missing_fields text[] NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (replay_id, transaction_id),
    UNIQUE (replay_id, event_ordinal),
    UNIQUE (replay_id, transaction_dt, transaction_id),
    FOREIGN KEY (replay_id) REFERENCES replay_runs (replay_id) ON DELETE CASCADE
);

CREATE TABLE score_records (
    replay_id uuid NOT NULL,
    score_id uuid NOT NULL,
    transaction_id bigint NOT NULL,
    risk_score double precision NOT NULL CHECK (
        risk_score NOT IN (
            'NaN'::double precision,
            'Infinity'::double precision,
            '-Infinity'::double precision
        )
    ),
    scored_at timestamptz NOT NULL,
    source_hash text NOT NULL CHECK (btrim(source_hash) <> ''),
    feature_version text NOT NULL CHECK (btrim(feature_version) <> ''),
    feature_hash text NOT NULL CHECK (btrim(feature_hash) <> ''),
    preprocessor_version text NOT NULL CHECK (btrim(preprocessor_version) <> ''),
    preprocessor_hash text NOT NULL CHECK (btrim(preprocessor_hash) <> ''),
    model_version text NOT NULL CHECK (btrim(model_version) <> ''),
    model_hash text NOT NULL CHECK (btrim(model_hash) <> ''),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (replay_id, score_id),
    UNIQUE (replay_id, transaction_id),
    UNIQUE (replay_id, score_id, transaction_id),
    FOREIGN KEY (replay_id, transaction_id)
        REFERENCES replay_transactions (replay_id, transaction_id)
        ON DELETE CASCADE
);

CREATE TABLE policy_versions (
    replay_id uuid NOT NULL,
    policy_version_id uuid NOT NULL,
    policy_name text NOT NULL CHECK (policy_name = 'daily-top-share-v1'),
    capacity_share numeric(8, 7) NOT NULL CHECK (capacity_share = 0.01),
    policy_hash text NOT NULL CHECK (btrim(policy_hash) <> ''),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (replay_id, policy_version_id),
    UNIQUE (replay_id, policy_name, policy_hash),
    FOREIGN KEY (replay_id) REFERENCES replay_runs (replay_id) ON DELETE CASCADE
);

CREATE TABLE case_recommendations (
    replay_id uuid NOT NULL,
    recommendation_id uuid NOT NULL,
    transaction_id bigint NOT NULL,
    score_id uuid NOT NULL,
    policy_version_id uuid NOT NULL,
    daily_rank integer NOT NULL CHECK (daily_rank > 0),
    daily_capacity integer NOT NULL CHECK (daily_capacity > 0),
    selection_reason text NOT NULL CHECK (btrim(selection_reason) <> ''),
    explanation_version text NOT NULL CHECK (btrim(explanation_version) <> ''),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (replay_id, recommendation_id),
    UNIQUE (replay_id, transaction_id),
    UNIQUE (replay_id, recommendation_id, transaction_id),
    UNIQUE (
        replay_id, recommendation_id, transaction_id, score_id, policy_version_id
    ),
    FOREIGN KEY (replay_id, transaction_id)
        REFERENCES replay_transactions (replay_id, transaction_id),
    FOREIGN KEY (replay_id, score_id, transaction_id)
        REFERENCES score_records (replay_id, score_id, transaction_id),
    FOREIGN KEY (replay_id, policy_version_id)
        REFERENCES policy_versions (replay_id, policy_version_id)
);

CREATE TABLE restricted_transaction_outcomes (
    replay_id uuid NOT NULL,
    transaction_id bigint NOT NULL,
    historical_outcome smallint NOT NULL CHECK (historical_outcome IN (0, 1)),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (replay_id, transaction_id),
    FOREIGN KEY (replay_id, transaction_id)
        REFERENCES replay_transactions (replay_id, transaction_id)
        ON DELETE CASCADE
);

CREATE TABLE analyst_decisions (
    replay_id uuid NOT NULL,
    decision_id uuid NOT NULL,
    recommendation_id uuid NOT NULL,
    action text NOT NULL CHECK (action IN ('dismiss', 'investigate', 'escalate')),
    reason text NOT NULL CHECK (btrim(reason) <> ''),
    decided_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (replay_id, decision_id),
    UNIQUE (replay_id, recommendation_id),
    UNIQUE (replay_id, decision_id, recommendation_id),
    FOREIGN KEY (replay_id, recommendation_id)
        REFERENCES case_recommendations (replay_id, recommendation_id)
);

CREATE TABLE outcome_reveals (
    replay_id uuid NOT NULL,
    reveal_id uuid NOT NULL,
    recommendation_id uuid NOT NULL,
    decision_id uuid NOT NULL,
    transaction_id bigint NOT NULL,
    revealed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (replay_id, reveal_id),
    UNIQUE (replay_id, recommendation_id),
    UNIQUE (replay_id, decision_id),
    UNIQUE (replay_id, reveal_id, recommendation_id),
    FOREIGN KEY (replay_id, recommendation_id, transaction_id)
        REFERENCES case_recommendations (
            replay_id, recommendation_id, transaction_id
        ),
    FOREIGN KEY (replay_id, decision_id, recommendation_id)
        REFERENCES analyst_decisions (replay_id, decision_id, recommendation_id),
    FOREIGN KEY (replay_id, transaction_id)
        REFERENCES restricted_transaction_outcomes (replay_id, transaction_id)
);

CREATE TABLE audit_events (
    replay_id uuid NOT NULL,
    audit_event_id bigint GENERATED ALWAYS AS IDENTITY,
    event_key uuid NOT NULL,
    event_type text NOT NULL CHECK (btrim(event_type) <> ''),
    recommendation_id uuid,
    decision_id uuid,
    reveal_id uuid,
    payload jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(payload) = 'object'),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (replay_id, audit_event_id),
    UNIQUE (replay_id, event_key),
    FOREIGN KEY (replay_id) REFERENCES replay_runs (replay_id),
    FOREIGN KEY (replay_id, recommendation_id)
        REFERENCES case_recommendations (replay_id, recommendation_id),
    FOREIGN KEY (replay_id, decision_id, recommendation_id)
        REFERENCES analyst_decisions (replay_id, decision_id, recommendation_id),
    FOREIGN KEY (replay_id, reveal_id, recommendation_id)
        REFERENCES outcome_reveals (replay_id, reveal_id, recommendation_id)
);

CREATE TABLE idempotency_requests (
    replay_id uuid NOT NULL,
    idempotency_request_id uuid NOT NULL,
    recommendation_id uuid,
    operation text NOT NULL CHECK (operation IN ('decision', 'reveal', 'complete')),
    idempotency_key text NOT NULL CHECK (btrim(idempotency_key) <> ''),
    request_hash char(64) NOT NULL CHECK (request_hash ~ '^[0-9a-f]{64}$'),
    request_payload jsonb NOT NULL CHECK (jsonb_typeof(request_payload) = 'object'),
    response_status integer,
    response_payload jsonb,
    request_state text NOT NULL DEFAULT 'pending'
        CHECK (request_state IN ('pending', 'completed', 'failed')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    completed_at timestamptz,
    PRIMARY KEY (replay_id, idempotency_request_id),
    UNIQUE (replay_id, operation, idempotency_key),
    FOREIGN KEY (replay_id) REFERENCES replay_runs (replay_id),
    FOREIGN KEY (replay_id, recommendation_id)
        REFERENCES case_recommendations (replay_id, recommendation_id),
    CONSTRAINT idempotency_completion_shape CHECK (
        (request_state = 'pending'
            AND response_status IS NULL
            AND response_payload IS NULL
            AND completed_at IS NULL)
        OR (request_state IN ('completed', 'failed')
            AND response_status IS NOT NULL
            AND response_payload IS NOT NULL
            AND completed_at IS NOT NULL)
    )
);

CREATE FUNCTION validate_replay_run_change()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    actual_events bigint;
    actual_scores bigint;
    actual_days bigint;
    first_day integer;
    last_day integer;
    minimum_ordinal integer;
    maximum_ordinal integer;
    order_is_invalid boolean;
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.playback_cursor <> 0 THEN
            RAISE EXCEPTION 'playback_cursor must start at 0';
        END IF;
        IF NEW.intake_sealed OR NEW.replay_state <> 'preparing' THEN
            RAISE EXCEPTION 'a replay must start unsealed in preparing state';
        END IF;
        RETURN NEW;
    END IF;

    IF ROW(
        NEW.replay_id, NEW.replay_key, NEW.replay_kind,
        NEW.declared_start_day, NEW.declared_end_day,
        NEW.expected_day_count, NEW.expected_event_count,
        NEW.expected_scored_row_count, NEW.source_run_id
    ) IS DISTINCT FROM ROW(
        OLD.replay_id, OLD.replay_key, OLD.replay_kind,
        OLD.declared_start_day, OLD.declared_end_day,
        OLD.expected_day_count, OLD.expected_event_count,
        OLD.expected_scored_row_count, OLD.source_run_id
    ) THEN
        RAISE EXCEPTION 'immutable replay declaration cannot be changed';
    END IF;

    IF OLD.intake_sealed AND NOT NEW.intake_sealed THEN
        RAISE EXCEPTION 'intake sealing is irreversible';
    END IF;
    IF OLD.replay_state = 'completed' AND NEW.replay_state <> 'completed' THEN
        RAISE EXCEPTION 'completed replay state is irreversible';
    END IF;
    IF OLD.replay_state = 'active' AND NEW.replay_state = 'preparing' THEN
        RAISE EXCEPTION 'replay state cannot move backward';
    END IF;
    IF OLD.replay_state = 'preparing' AND NEW.replay_state = 'completed' THEN
        RAISE EXCEPTION 'replay state cannot skip active';
    END IF;
    IF NEW.replay_state IN ('active', 'completed') AND NOT NEW.intake_sealed THEN
        RAISE EXCEPTION 'only a sealed replay may become active or completed';
    END IF;
    IF NEW.replay_state = 'completed'
       AND NEW.playback_cursor <> NEW.expected_event_count THEN
        RAISE EXCEPTION 'completion requires the final playback cursor';
    END IF;

    IF NEW.playback_cursor < OLD.playback_cursor THEN
        RAISE EXCEPTION 'playback_cursor cannot move backward';
    END IF;
    IF NEW.playback_cursor > OLD.playback_cursor + 1 THEN
        RAISE EXCEPTION 'playback_cursor advances one event at a time';
    END IF;
    IF NEW.playback_cursor <> OLD.playback_cursor AND NOT NEW.intake_sealed THEN
        RAISE EXCEPTION 'playback_cursor cannot advance before intake is sealed';
    END IF;

    IF NOT OLD.intake_sealed AND NEW.intake_sealed THEN
        SELECT count(*), count(DISTINCT relative_day), min(relative_day),
               max(relative_day), min(event_ordinal), max(event_ordinal)
        INTO actual_events, actual_days, first_day, last_day,
             minimum_ordinal, maximum_ordinal
        FROM replay_transactions
        WHERE replay_id = NEW.replay_id;

        IF actual_events <> NEW.expected_event_count THEN
            RAISE EXCEPTION 'event count does not reconcile: expected %, actual %',
                NEW.expected_event_count, actual_events;
        END IF;
        IF actual_days <> NEW.expected_day_count
           OR first_day <> NEW.declared_start_day
           OR last_day <> NEW.declared_end_day THEN
            RAISE EXCEPTION 'declared day bounds/count do not reconcile';
        END IF;
        IF minimum_ordinal <> 1 OR maximum_ordinal <> NEW.expected_event_count THEN
            RAISE EXCEPTION 'event ordinals are not contiguous from 1';
        END IF;

        SELECT EXISTS (
            SELECT 1
            FROM (
                SELECT transaction_dt, transaction_id,
                       lag(transaction_dt) OVER (ORDER BY event_ordinal) AS prior_dt,
                       lag(transaction_id) OVER (ORDER BY event_ordinal) AS prior_id
                FROM replay_transactions
                WHERE replay_id = NEW.replay_id
            ) ordered_events
            WHERE transaction_dt < prior_dt
               OR (transaction_dt = prior_dt AND transaction_id <= prior_id)
        ) INTO order_is_invalid;
        IF order_is_invalid THEN
            RAISE EXCEPTION 'events violate deterministic event order';
        END IF;

        SELECT count(*) INTO actual_scores
        FROM score_records
        WHERE replay_id = NEW.replay_id;
        IF actual_scores <> NEW.expected_scored_row_count THEN
            RAISE EXCEPTION 'score count does not reconcile: expected %, actual %',
                NEW.expected_scored_row_count, actual_scores;
        END IF;
        NEW.sealed_at := clock_timestamp();
    END IF;

    IF NEW.replay_state = 'completed' AND OLD.replay_state <> 'completed' THEN
        NEW.completed_at := clock_timestamp();
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER replay_runs_validate_insert
BEFORE INSERT ON replay_runs
FOR EACH ROW EXECUTE FUNCTION validate_replay_run_change();

CREATE TRIGGER replay_runs_validate_update
BEFORE UPDATE ON replay_runs
FOR EACH ROW EXECUTE FUNCTION validate_replay_run_change();

CREATE FUNCTION protect_transaction_identity()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF ROW(NEW.replay_id, NEW.transaction_id, NEW.event_ordinal,
           NEW.transaction_dt, NEW.relative_day)
       IS DISTINCT FROM
       ROW(OLD.replay_id, OLD.transaction_id, OLD.event_ordinal,
           OLD.transaction_dt, OLD.relative_day) THEN
        RAISE EXCEPTION 'immutable event identity or order cannot be changed';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER replay_transactions_immutable_identity
BEFORE UPDATE ON replay_transactions
FOR EACH ROW EXECUTE FUNCTION protect_transaction_identity();

CREATE FUNCTION protect_snapshot_identity()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_TABLE_NAME = 'score_records'
       AND ROW(NEW.replay_id, NEW.score_id, NEW.transaction_id)
           IS DISTINCT FROM ROW(OLD.replay_id, OLD.score_id, OLD.transaction_id) THEN
        RAISE EXCEPTION 'immutable score identity cannot be changed';
    ELSIF TG_TABLE_NAME = 'policy_versions'
       AND ROW(NEW.replay_id, NEW.policy_version_id, NEW.policy_name,
               NEW.capacity_share, NEW.policy_hash)
           IS DISTINCT FROM ROW(OLD.replay_id, OLD.policy_version_id,
               OLD.policy_name, OLD.capacity_share, OLD.policy_hash) THEN
        RAISE EXCEPTION 'immutable policy identity cannot be changed';
    ELSIF TG_TABLE_NAME = 'case_recommendations'
       AND ROW(NEW.replay_id, NEW.recommendation_id, NEW.transaction_id,
               NEW.score_id, NEW.policy_version_id, NEW.daily_rank,
               NEW.daily_capacity)
           IS DISTINCT FROM ROW(OLD.replay_id, OLD.recommendation_id,
               OLD.transaction_id, OLD.score_id, OLD.policy_version_id,
               OLD.daily_rank, OLD.daily_capacity) THEN
        RAISE EXCEPTION 'immutable recommendation provenance cannot be changed';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER score_records_immutable_identity
BEFORE UPDATE ON score_records
FOR EACH ROW EXECUTE FUNCTION protect_snapshot_identity();
CREATE TRIGGER policy_versions_immutable_identity
BEFORE UPDATE ON policy_versions
FOR EACH ROW EXECUTE FUNCTION protect_snapshot_identity();
CREATE TRIGGER case_recommendations_immutable_provenance
BEFORE UPDATE ON case_recommendations
FOR EACH ROW EXECUTE FUNCTION protect_snapshot_identity();

CREATE FUNCTION protect_sealed_snapshot()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    target_replay_id uuid;
    sealed boolean;
BEGIN
    target_replay_id := CASE WHEN TG_OP = 'DELETE' THEN OLD.replay_id ELSE NEW.replay_id END;
    SELECT intake_sealed INTO sealed
    FROM replay_runs
    WHERE replay_id = target_replay_id;
    IF sealed THEN
        RAISE EXCEPTION 'sealed replay snapshot cannot be modified';
    END IF;
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END;
$$;

CREATE TRIGGER replay_transactions_protect_sealed
BEFORE INSERT OR UPDATE OR DELETE ON replay_transactions
FOR EACH ROW EXECUTE FUNCTION protect_sealed_snapshot();
CREATE TRIGGER score_records_protect_sealed
BEFORE INSERT OR UPDATE OR DELETE ON score_records
FOR EACH ROW EXECUTE FUNCTION protect_sealed_snapshot();
CREATE TRIGGER policy_versions_protect_sealed
BEFORE INSERT OR UPDATE OR DELETE ON policy_versions
FOR EACH ROW EXECUTE FUNCTION protect_sealed_snapshot();
CREATE TRIGGER case_recommendations_protect_sealed
BEFORE INSERT OR UPDATE OR DELETE ON case_recommendations
FOR EACH ROW EXECUTE FUNCTION protect_sealed_snapshot();
CREATE TRIGGER outcomes_protect_sealed
BEFORE INSERT OR UPDATE OR DELETE ON restricted_transaction_outcomes
FOR EACH ROW EXECUTE FUNCTION protect_sealed_snapshot();

CREATE FUNCTION reject_update_or_delete()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'immutable % records cannot be updated or deleted', TG_TABLE_NAME;
END;
$$;

CREATE TRIGGER outcomes_immutable
BEFORE UPDATE OR DELETE ON restricted_transaction_outcomes
FOR EACH ROW EXECUTE FUNCTION reject_update_or_delete();
CREATE TRIGGER analyst_decisions_immutable
BEFORE UPDATE OR DELETE ON analyst_decisions
FOR EACH ROW EXECUTE FUNCTION reject_update_or_delete();
CREATE TRIGGER outcome_reveals_immutable
BEFORE UPDATE OR DELETE ON outcome_reveals
FOR EACH ROW EXECUTE FUNCTION reject_update_or_delete();
CREATE TRIGGER audit_events_append_only
BEFORE UPDATE OR DELETE ON audit_events
FOR EACH ROW EXECUTE FUNCTION reject_update_or_delete();

CREATE FUNCTION validate_idempotency_update()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF ROW(
        NEW.replay_id, NEW.idempotency_request_id, NEW.recommendation_id,
        NEW.operation, NEW.idempotency_key, NEW.request_hash,
        NEW.request_payload, NEW.created_at
    ) IS DISTINCT FROM ROW(
        OLD.replay_id, OLD.idempotency_request_id, OLD.recommendation_id,
        OLD.operation, OLD.idempotency_key, OLD.request_hash,
        OLD.request_payload, OLD.created_at
    ) THEN
        RAISE EXCEPTION 'immutable idempotency request identity cannot be changed';
    END IF;
    IF OLD.request_state <> 'pending' THEN
        RAISE EXCEPTION 'completed idempotency request is immutable';
    END IF;
    IF NEW.request_state = 'pending' THEN
        RAISE EXCEPTION 'idempotency update must finalize the request';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER idempotency_requests_validate_update
BEFORE UPDATE ON idempotency_requests
FOR EACH ROW EXECUTE FUNCTION validate_idempotency_update();
