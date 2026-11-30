-- ============================================================
-- Project: ShipSense 360
-- Phase: 03 - Warehouse Architecture and Dimensional Modelling
-- File: sql/schemas/01_create_schemas.sql
-- Purpose: Create the logical database schemas.
-- Target database: shipsense360
-- ============================================================

BEGIN;

-- Prevent accidental execution in the wrong database.

DO $$
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION
            'Incorrect database: %. Expected shipsense360.',
            current_database();
    END IF;
END;
$$;


-- 1. Staging schema
-- Stores ingested source records before transformation.

CREATE SCHEMA IF NOT EXISTS staging;

COMMENT ON SCHEMA staging IS
    'Source ingestion and staging data for ETL processing.';


-- 2. Warehouse schema
-- Stores dimensional fact and dimension tables.

CREATE SCHEMA IF NOT EXISTS warehouse;

COMMENT ON SCHEMA warehouse IS
    'Dimensional warehouse containing facts and dimensions.';


-- 3. Mart schema
-- Stores business-oriented analytical views and datasets.

CREATE SCHEMA IF NOT EXISTS mart;

COMMENT ON SCHEMA mart IS
    'Business-oriented analytical data marts.';


-- 4. Audit schema
-- Stores ETL execution and data quality metadata.

CREATE SCHEMA IF NOT EXISTS audit;

COMMENT ON SCHEMA audit IS
    'ETL batch metadata, execution logs and validation records.';


COMMIT;