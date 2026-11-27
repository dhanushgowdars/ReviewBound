ALTER TABLE case_recommendations
    ADD CONSTRAINT recommendation_score_explanation_key
    UNIQUE (replay_id, recommendation_id, score_id);

CREATE TABLE model_explanations (
    replay_id uuid NOT NULL,
    explanation_id uuid NOT NULL,
    recommendation_id uuid NOT NULL,
    score_id uuid NOT NULL,
    explanation_version text NOT NULL CHECK (btrim(explanation_version) <> ''),
    source_hash text NOT NULL CHECK (btrim(source_hash) <> ''),
    feature_version text NOT NULL CHECK (btrim(feature_version) <> ''),
    feature_hash text NOT NULL CHECK (btrim(feature_hash) <> ''),
    preprocessor_version text NOT NULL CHECK (btrim(preprocessor_version) <> ''),
    preprocessor_hash text NOT NULL CHECK (btrim(preprocessor_hash) <> ''),
    model_version text NOT NULL CHECK (btrim(model_version) <> ''),
    model_hash text NOT NULL CHECK (btrim(model_hash) <> ''),
    base_value double precision NOT NULL CHECK (
        base_value NOT IN ('NaN'::double precision, 'Infinity'::double precision,
                           '-Infinity'::double precision)
    ),
    raw_margin double precision NOT NULL CHECK (
        raw_margin NOT IN ('NaN'::double precision, 'Infinity'::double precision,
                           '-Infinity'::double precision)
    ),
    reconciliation_error double precision NOT NULL
        CHECK (reconciliation_error >= 0 AND reconciliation_error <= 0.00000001),
    grouped_contributions jsonb NOT NULL
        CHECK (jsonb_typeof(grouped_contributions) = 'array'),
    top_positive jsonb NOT NULL CHECK (jsonb_typeof(top_positive) = 'array'),
    top_negative jsonb NOT NULL CHECK (jsonb_typeof(top_negative) = 'array'),
    interpretation text NOT NULL CHECK (btrim(interpretation) <> ''),
    content_digest char(64) NOT NULL CHECK (content_digest ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (replay_id, explanation_id),
    UNIQUE (replay_id, recommendation_id, explanation_version),
    FOREIGN KEY (replay_id, recommendation_id, score_id)
        REFERENCES case_recommendations (replay_id, recommendation_id, score_id),
    FOREIGN KEY (replay_id, score_id)
        REFERENCES score_records (replay_id, score_id)
);

CREATE TRIGGER model_explanations_append_only
BEFORE UPDATE OR DELETE ON model_explanations
FOR EACH ROW EXECUTE FUNCTION reject_update_or_delete();
