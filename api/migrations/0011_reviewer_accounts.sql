-- Stage 8: reviewer accounts, server-side sessions and sign-in attempts, for one merchant scope.
-- Passwords are kept only as scrypt hashes; session tokens only as SHA-256 hashes. Accounts are made
-- on the server (scripts/reviewer_accounts.py), never through the API. Nothing here is ever deleted:
-- an account is disabled and a session is revoked or expires.

CREATE TABLE merchant_reviewers (
    reviewer_id bigserial PRIMARY KEY,
    environment text NOT NULL CHECK (environment = 'test'),
    account_fingerprint text NOT NULL CHECK (account_fingerprint ~ '^[0-9a-f]{64}$'),
    username text NOT NULL CHECK (username ~ '^[a-z][a-z0-9_.-]{2,39}$'),
    display_name text NOT NULL CHECK (length(display_name) BETWEEN 1 AND 80),
    password_hash text NOT NULL CHECK (password_hash ~ '^scrypt\$\d+\$\d+\$\d+\$[0-9a-f]{32}\$[0-9a-f]{128}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    password_changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    disabled_at timestamptz,
    UNIQUE (environment, account_fingerprint, username)
);

CREATE TABLE merchant_reviewer_sessions (
    token_hash text PRIMARY KEY CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    reviewer_id bigint NOT NULL REFERENCES merchant_reviewers (reviewer_id),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    last_seen_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    idle_expires_at timestamptz NOT NULL,
    absolute_expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    CHECK (idle_expires_at <= absolute_expires_at AND created_at < absolute_expires_at)
);
CREATE INDEX merchant_reviewer_sessions_reviewer ON merchant_reviewer_sessions (reviewer_id);

CREATE TABLE merchant_reviewer_sign_in_attempts (
    attempt_id bigserial PRIMARY KEY,
    environment text NOT NULL,
    account_fingerprint text NOT NULL,
    username text NOT NULL,
    succeeded boolean NOT NULL,
    attempted_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX merchant_reviewer_attempts_recent
    ON merchant_reviewer_sign_in_attempts (environment, account_fingerprint, username, attempted_at);

CREATE FUNCTION merchant_reviewer_records_protect() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'reviewer records are never deleted';
    END IF;
    IF TG_TABLE_NAME = 'merchant_reviewers' THEN
        IF NEW.reviewer_id <> OLD.reviewer_id OR NEW.environment <> OLD.environment
           OR NEW.account_fingerprint <> OLD.account_fingerprint OR NEW.username <> OLD.username
           OR NEW.created_at <> OLD.created_at THEN
            RAISE EXCEPTION 'a reviewer''s identity and scope never change';
        END IF;
        IF OLD.disabled_at IS NOT NULL AND NEW.disabled_at IS DISTINCT FROM OLD.disabled_at THEN
            RAISE EXCEPTION 'a disabled reviewer stays disabled';
        END IF;
    ELSIF TG_TABLE_NAME = 'merchant_reviewer_sessions' THEN
        IF NEW.token_hash <> OLD.token_hash OR NEW.reviewer_id <> OLD.reviewer_id
           OR NEW.created_at <> OLD.created_at OR NEW.absolute_expires_at <> OLD.absolute_expires_at THEN
            RAISE EXCEPTION 'a session''s owner and limits never change';
        END IF;
        IF OLD.revoked_at IS NOT NULL AND NEW IS DISTINCT FROM OLD THEN
            RAISE EXCEPTION 'a revoked session never changes';
        END IF;
    ELSE
        RAISE EXCEPTION 'sign-in attempts are append-only';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER merchant_reviewers_protect BEFORE UPDATE OR DELETE ON merchant_reviewers
    FOR EACH ROW EXECUTE FUNCTION merchant_reviewer_records_protect();
CREATE TRIGGER merchant_reviewer_sessions_protect BEFORE UPDATE OR DELETE ON merchant_reviewer_sessions
    FOR EACH ROW EXECUTE FUNCTION merchant_reviewer_records_protect();
CREATE TRIGGER merchant_reviewer_attempts_protect BEFORE UPDATE OR DELETE ON merchant_reviewer_sign_in_attempts
    FOR EACH ROW EXECUTE FUNCTION merchant_reviewer_records_protect();
