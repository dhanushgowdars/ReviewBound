-- Adds one replay kind for the invented demo day (D-010). The smoke and full rules, the day
-- range and the sealing, decision, reveal and audit protections are all left as they were.

ALTER TABLE replay_runs DROP CONSTRAINT replay_kind_valid;
ALTER TABLE replay_runs ADD CONSTRAINT replay_kind_valid
    CHECK (replay_kind IN ('smoke', 'full', 'synthetic_demo'));
ALTER TABLE replay_runs ADD CONSTRAINT replay_synthetic_demo_contract CHECK (
    replay_kind <> 'synthetic_demo'
    OR (
        declared_start_day BETWEEN 102 AND 140
        AND declared_end_day = declared_start_day
        AND expected_day_count = 1
        AND expected_event_count = 200
        AND expected_scored_row_count = 200
    )
);

-- Invented and historical runs may never share a database.
CREATE FUNCTION protect_evidence_source()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM replay_runs
        WHERE (replay_kind = 'synthetic_demo') = (NEW.replay_kind = 'synthetic_demo')
    ) THEN
        -- Only the first run in a database waits here, so two first runs cannot both pass.
        PERFORM pg_advisory_xact_lock(7265429932);
    END IF;
    IF EXISTS (
        SELECT 1 FROM replay_runs
        WHERE (replay_kind = 'synthetic_demo') <> (NEW.replay_kind = 'synthetic_demo')
    ) THEN
        RAISE EXCEPTION
            'a database holds one evidence source: synthetic and historical runs cannot mix';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER replay_runs_protect_evidence_source
BEFORE INSERT ON replay_runs
FOR EACH ROW EXECUTE FUNCTION protect_evidence_source();

-- Demo points may only score demo runs, and nothing else may score them.
CREATE FUNCTION protect_scorer_source()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    kind text;
BEGIN
    SELECT replay_kind INTO kind FROM replay_runs WHERE replay_id = NEW.replay_id;
    IF FOUND AND (kind = 'synthetic_demo') <> (NEW.model_version LIKE 'demo-points-%') THEN
        RAISE EXCEPTION 'demo points belong only to synthetic demo runs, not to a % run using %',
            kind, NEW.model_version;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER score_records_protect_scorer_source
BEFORE INSERT OR UPDATE ON score_records
FOR EACH ROW EXECUTE FUNCTION protect_scorer_source();
CREATE TRIGGER model_explanations_protect_scorer_source
BEFORE INSERT ON model_explanations
FOR EACH ROW EXECUTE FUNCTION protect_scorer_source();
