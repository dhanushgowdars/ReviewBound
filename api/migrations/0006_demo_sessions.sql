-- Private visitor sessions for the synthetic demo (D-010). Historical runs never use these
-- tables, and the only new rule on an existing table applies to synthetic runs alone.

CREATE TABLE demo_sessions (
    session_id uuid PRIMARY KEY,
    start_key_hash char(64) NOT NULL UNIQUE CHECK (start_key_hash ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    expires_at timestamptz NOT NULL,
    CHECK (expires_at > created_at)
);

-- A session can have several tokens, because a retried start must hand out a working cookie
-- although the first one was never stored. Only hashes are kept.
CREATE TABLE demo_session_tokens (
    token_hash char(64) PRIMARY KEY CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    session_id uuid NOT NULL REFERENCES demo_sessions (session_id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX demo_session_tokens_session ON demo_session_tokens (session_id);

-- Written before the run itself, so an interrupted start can be found and finished. That is
-- why replay_id has no foreign key.
CREATE TABLE demo_runs (
    session_id uuid NOT NULL REFERENCES demo_sessions (session_id),
    run_number integer NOT NULL CHECK (run_number > 0),
    replay_id uuid NOT NULL UNIQUE,
    replay_key text NOT NULL UNIQUE CHECK (btrim(replay_key) <> ''),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    ready_at timestamptz,
    PRIMARY KEY (session_id, run_number)
);
CREATE INDEX demo_runs_created ON demo_runs (created_at);

CREATE FUNCTION protect_demo_run()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.ready_at IS NOT NULL OR NEW.ready_at IS NULL
       OR ROW(NEW.session_id, NEW.run_number, NEW.replay_id, NEW.replay_key, NEW.created_at)
          IS DISTINCT FROM
          ROW(OLD.session_id, OLD.run_number, OLD.replay_id, OLD.replay_key, OLD.created_at) THEN
        RAISE EXCEPTION 'a demo run can only be marked ready, once';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER demo_sessions_append_only
BEFORE UPDATE OR DELETE ON demo_sessions
FOR EACH ROW EXECUTE FUNCTION reject_update_or_delete();
CREATE TRIGGER demo_session_tokens_append_only
BEFORE UPDATE OR DELETE ON demo_session_tokens
FOR EACH ROW EXECUTE FUNCTION reject_update_or_delete();
CREATE TRIGGER demo_runs_no_delete
BEFORE DELETE ON demo_runs
FOR EACH ROW EXECUTE FUNCTION reject_update_or_delete();
CREATE TRIGGER demo_runs_ready_once
BEFORE UPDATE ON demo_runs
FOR EACH ROW EXECUTE FUNCTION protect_demo_run();

CREATE FUNCTION require_finished_demo_review()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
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

CREATE TRIGGER replay_runs_finished_demo_review
BEFORE UPDATE ON replay_runs
FOR EACH ROW
WHEN (NEW.replay_kind = 'synthetic_demo'
      AND NEW.replay_state = 'completed' AND OLD.replay_state <> 'completed')
EXECUTE FUNCTION require_finished_demo_review();
