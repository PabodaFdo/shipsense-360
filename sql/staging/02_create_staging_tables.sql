-- ============================================================
-- Project: ShipSense 360
-- Phase: 03 - Warehouse Architecture and Dimensional Modelling
-- File: sql/staging/02_create_staging_tables.sql
-- Purpose: Create ingestion metadata and staging tables.
-- Target database: shipsense360
-- ============================================================

BEGIN;

-- Prevent execution in an incorrect database.

DO $$
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION
            'Incorrect database: %. Expected shipsense360.',
            current_database();
    END IF;
END;
$$;


-- ============================================================
-- 1. ETL batch metadata table
-- Grain: One row per ingestion attempt.
-- ============================================================

CREATE TABLE IF NOT EXISTS audit.etl_batch (

    batch_id BIGINT
        GENERATED ALWAYS AS IDENTITY,

    source_filename TEXT NOT NULL,

    source_sha256 VARCHAR(64) NOT NULL,

    started_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    finished_at TIMESTAMPTZ,

    status VARCHAR(20) NOT NULL
        DEFAULT 'STARTED',

    source_row_count BIGINT,

    staged_row_count BIGINT,

    error_message TEXT,

    -- Primary key

    CONSTRAINT pk_etl_batch
        PRIMARY KEY (batch_id),

    -- Source filename must not be blank.

    CONSTRAINT chk_batch_filename
        CHECK (BTRIM(source_filename) <> ''),

    -- SHA-256 must contain 64 hexadecimal characters.

    CONSTRAINT chk_batch_checksum
        CHECK (source_sha256 ~ '^[0-9a-f]{64}$'),

    -- Restrict permitted execution statuses.

    CONSTRAINT chk_batch_status
        CHECK (
            status IN (
                'STARTED',
                'SUCCEEDED',
                'FAILED'
            )
        ),

    -- Record counts must not be negative.

    CONSTRAINT chk_batch_source_count
        CHECK (source_row_count >= 0),

    CONSTRAINT chk_batch_staged_count
        CHECK (staged_row_count >= 0),

    -- Finish time must not precede start time.

    CONSTRAINT chk_batch_execution_time
        CHECK (
            finished_at IS NULL
            OR finished_at >= started_at
        )

);

COMMENT ON TABLE audit.etl_batch IS
    'One record per source ingestion attempt.';

COMMENT ON COLUMN audit.etl_batch.source_sha256 IS
    'SHA-256 checksum of the original source file.';


-- ============================================================
-- 2. DataCo staging table
-- Grain: One source data record per ingestion batch.
-- ============================================================

CREATE TABLE IF NOT EXISTS staging.dataco_raw (

    batch_id BIGINT NOT NULL,

    source_row_number BIGINT NOT NULL,

    source_payload JSONB NOT NULL,

    ingested_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    -- Composite primary key.

    CONSTRAINT pk_dataco_raw
        PRIMARY KEY (
            batch_id,
            source_row_number
        ),

    -- Every staged record must belong to a valid batch.

    CONSTRAINT fk_dataco_raw_batch
        FOREIGN KEY (batch_id)
        REFERENCES audit.etl_batch (batch_id),

    -- Source record numbering starts at one.

    CONSTRAINT chk_dataco_source_row
        CHECK (source_row_number > 0),

    -- Payload must be a non-empty JSON object.

    CONSTRAINT chk_dataco_payload
        CHECK (
            jsonb_typeof(source_payload) = 'object'
            AND source_payload <> '{}'::jsonb
        )

);

COMMENT ON TABLE staging.dataco_raw IS
    'Source records staged after sensitive field filtering.';

COMMENT ON COLUMN staging.dataco_raw.source_row_number IS
    'One-based logical source data record number, excluding the header.';

COMMENT ON COLUMN staging.dataco_raw.source_payload IS
    'Approved source fields before core business transformations.';


-- ============================================================
-- 3. Supporting index
-- ============================================================

-- Supports lookup of previous ingestion attempts
-- for the same source file content.

CREATE INDEX IF NOT EXISTS idx_etl_batch_checksum
    ON audit.etl_batch (source_sha256);


COMMIT;