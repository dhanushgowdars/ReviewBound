DO $$
DECLARE
    invalid_row record;
BEGIN
    SELECT
        transaction.replay_id,
        transaction.transaction_id,
        transaction.transaction_dt,
        transaction.relative_day,
        transaction.transaction_dt / 86400 AS derived_day,
        replay.declared_start_day,
        replay.declared_end_day
    INTO invalid_row
    FROM replay_transactions AS transaction
    JOIN replay_runs AS replay USING (replay_id)
    WHERE transaction.relative_day <> transaction.transaction_dt / 86400
       OR transaction.relative_day NOT BETWEEN
            replay.declared_start_day AND replay.declared_end_day
    ORDER BY transaction.replay_id, transaction.event_ordinal
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION
            '0002 event-time integrity found existing invalid row: replay %, transaction %, TransactionDT %, stored day %, derived day %, declared days %-%',
            invalid_row.replay_id,
            invalid_row.transaction_id,
            invalid_row.transaction_dt,
            invalid_row.relative_day,
            invalid_row.derived_day,
            invalid_row.declared_start_day,
            invalid_row.declared_end_day;
    END IF;
END;
$$;

ALTER TABLE replay_transactions
ADD CONSTRAINT replay_transaction_day_matches_time
CHECK (relative_day = transaction_dt / 86400);

CREATE OR REPLACE FUNCTION protect_snapshot_identity()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_TABLE_NAME = 'score_records' THEN
        IF ROW(NEW.replay_id, NEW.score_id, NEW.transaction_id)
           IS DISTINCT FROM ROW(OLD.replay_id, OLD.score_id, OLD.transaction_id) THEN
            RAISE EXCEPTION 'immutable score identity cannot be changed';
        END IF;
    ELSIF TG_TABLE_NAME = 'policy_versions' THEN
        IF ROW(NEW.replay_id, NEW.policy_version_id, NEW.policy_name,
               NEW.capacity_share, NEW.policy_hash)
           IS DISTINCT FROM ROW(OLD.replay_id, OLD.policy_version_id,
               OLD.policy_name, OLD.capacity_share, OLD.policy_hash) THEN
            RAISE EXCEPTION 'immutable policy identity cannot be changed';
        END IF;
    ELSIF TG_TABLE_NAME = 'case_recommendations' THEN
        IF ROW(NEW.replay_id, NEW.recommendation_id, NEW.transaction_id,
               NEW.score_id, NEW.policy_version_id, NEW.daily_rank,
               NEW.daily_capacity)
           IS DISTINCT FROM ROW(OLD.replay_id, OLD.recommendation_id,
               OLD.transaction_id, OLD.score_id, OLD.policy_version_id,
               OLD.daily_rank, OLD.daily_capacity) THEN
            RAISE EXCEPTION 'immutable recommendation provenance cannot be changed';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION protect_sealed_snapshot()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    target_replay_id uuid;
    sealed boolean;
    declared_start integer;
    declared_end integer;
    derived_day bigint;
BEGIN
    target_replay_id := CASE
        WHEN TG_OP = 'DELETE' THEN OLD.replay_id
        ELSE NEW.replay_id
    END;

    SELECT intake_sealed, declared_start_day, declared_end_day
    INTO sealed, declared_start, declared_end
    FROM replay_runs
    WHERE replay_id = target_replay_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'snapshot mutation references unknown replay %',
            target_replay_id;
    END IF;
    IF sealed THEN
        RAISE EXCEPTION 'sealed replay snapshot cannot be modified';
    END IF;

    IF TG_TABLE_NAME = 'replay_transactions' AND TG_OP <> 'DELETE' THEN
        derived_day := NEW.transaction_dt / 86400;
        IF NEW.relative_day <> derived_day THEN
            RAISE EXCEPTION
                'relative_day must equal TransactionDT day: stored %, derived %',
                NEW.relative_day, derived_day;
        END IF;
        IF NEW.relative_day NOT BETWEEN declared_start AND declared_end THEN
            RAISE EXCEPTION
                'transaction day % is outside declared replay period %-%',
                NEW.relative_day, declared_start, declared_end;
        END IF;
    END IF;

    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END;
$$;
