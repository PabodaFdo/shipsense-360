-- ShipSense 360 | Initial full-load acceptance tests (Phase 4)
-- Run only after loading the original validated snapshot.
-- Read-only; failures raise an exception and stop psql with ON_ERROR_STOP=1.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
DO $test$
DECLARE
    d RECORD;
    n BIGINT;
    unknown_n BIGINT;
    m RECORD;
    actual DOUBLE PRECISION;
    tolerance CONSTANT DOUBLE PRECISION := 0.0001;
BEGIN
    IF current_database() <> 'shipsense360' THEN
        RAISE EXCEPTION 'Incorrect database';
    END IF;
    FOR d IN SELECT * FROM (VALUES
        ('dim_date','date_key',1134),
        ('dim_shipping_mode','shipping_mode_key',5),
        ('dim_destination','destination_key',3773),
        ('dim_customer_segment','customer_segment_key',4),
        ('dim_product','product_key',119),
        ('dim_fulfillment_outcome','fulfillment_outcome_key',5),
        ('dim_order_status','order_status_key',10)
    ) AS v(tbl,key_col,expected) LOOP
        EXECUTE format('SELECT count(*), count(*) FILTER (WHERE %I=0) FROM warehouse.%I',d.key_col,d.tbl)
            INTO n,unknown_n;
        IF n <> d.expected OR unknown_n <> 1 THEN
            RAISE EXCEPTION '% expected % rows and 1 unknown, got % rows and % unknown',d.tbl,d.expected,n,unknown_n;
        END IF;
        RAISE NOTICE 'PASS: % rows = %',d.tbl,n;
    END LOOP;
    IF (SELECT count(*) FROM warehouse.dim_date WHERE full_date BETWEEN DATE '2015-01-01' AND DATE '2018-02-06') <> 1133 THEN
        RAISE EXCEPTION 'Calendar coverage mismatch';
    END IF;
    IF (SELECT count(*) FROM warehouse.fact_order_fulfillment) <> 65752
        OR (SELECT count(DISTINCT order_id) FROM warehouse.fact_order_fulfillment) <> 65752
        OR (SELECT sum(order_count) FROM warehouse.fact_order_fulfillment) IS DISTINCT FROM 65752::BIGINT THEN
        RAISE EXCEPTION 'Order count / grain mismatch';
    END IF;
    IF (SELECT count(*) FROM warehouse.fact_order_item) <> 180519
        OR (SELECT count(DISTINCT order_item_id) FROM warehouse.fact_order_item) <> 180519
        OR (SELECT sum(quantity) FROM warehouse.fact_order_item) IS DISTINCT FROM 384079::NUMERIC THEN
        RAISE EXCEPTION 'Item count / grain / quantity mismatch';
    END IF;
    RAISE NOTICE 'PASS: order and item grains, counts and quantity';
    FOR m IN SELECT * FROM (VALUES
        ('recorded_line_sales',36784735.0133798420::DOUBLE PRECISION),
        ('recorded_discount_amount',3730378.4025925691::DOUBLE PRECISION),
        ('recorded_net_amount',33054402.3802166134::DOUBLE PRECISION),
        ('recorded_item_profit',3966902.9740503570::DOUBLE PRECISION)
    ) AS v(col,expected) LOOP
        EXECUTE format('SELECT sum(%I) FROM warehouse.fact_order_item',m.col) INTO actual;
        IF actual IS NULL OR NOT (abs(actual-m.expected) <= tolerance) THEN
            RAISE EXCEPTION '% total mismatch: expected %, got %, tolerance %',m.col,m.expected,actual,tolerance;
        END IF;
        RAISE NOTICE 'PASS: % total = % (difference %)',m.col,actual,actual-m.expected;
    END LOOP;
    IF EXISTS (SELECT 1 FROM warehouse.fact_order_fulfillment f WHERE 0 IN (f.order_date_key,f.shipping_date_key,f.shipping_mode_key,f.destination_key,f.customer_segment_key,f.fulfillment_outcome_key,f.order_status_key))
        OR EXISTS (SELECT 1 FROM warehouse.fact_order_item i WHERE 0 IN (i.product_key,i.order_date_key,i.shipping_date_key,i.shipping_mode_key,i.destination_key,i.customer_segment_key,i.fulfillment_outcome_key,i.order_status_key)) THEN
        RAISE EXCEPTION 'Unexpected unknown dimension references in initial snapshot';
    END IF;
    IF EXISTS (
        SELECT 1 FROM warehouse.fact_order_item i
        LEFT JOIN warehouse.fact_order_fulfillment f USING (order_id)
        WHERE f.order_id IS NULL OR ROW(i.order_date_key,i.shipping_date_key,i.shipping_mode_key,i.destination_key,i.customer_segment_key,i.fulfillment_outcome_key,i.order_status_key)
            IS DISTINCT FROM ROW(f.order_date_key,f.shipping_date_key,f.shipping_mode_key,f.destination_key,f.customer_segment_key,f.fulfillment_outcome_key,f.order_status_key)
    ) THEN RAISE EXCEPTION 'Missing parent or inconsistent shared dimension keys'; END IF;
    IF EXISTS (
        SELECT 1 FROM warehouse.fact_order_fulfillment f
        JOIN warehouse.dim_date od ON od.date_key=f.order_date_key
        JOIN warehouse.dim_date sd ON sd.date_key=f.shipping_date_key
        WHERE od.full_date IS DISTINCT FROM f.order_datetime::DATE OR sd.full_date IS DISTINCT FROM f.shipping_datetime::DATE
           OR f.actual_shipping_calendar_days IS DISTINCT FROM (f.shipping_datetime::DATE-f.order_datetime::DATE)::BIGINT
    ) THEN RAISE EXCEPTION 'Date role or calendar duration mismatch'; END IF;
    RAISE NOTICE 'PASS: known dimension references, parent consistency and date roles';
    FOR d IN SELECT * FROM (VALUES ('Late delivery',36048),('Advance shipping',15127),('Shipping on time',11722),('Shipping canceled',2855)) AS v(label,expected) LOOP
        SELECT count(*) INTO n FROM warehouse.fact_order_fulfillment f JOIN warehouse.dim_fulfillment_outcome o USING (fulfillment_outcome_key) WHERE o.delivery_status_source=d.label;
        IF n <> d.expected THEN RAISE EXCEPTION 'Outcome % mismatch: expected %, got %',d.label,d.expected,n; END IF;
    END LOOP;
    IF EXISTS (SELECT 1 FROM warehouse.fact_order_fulfillment f JOIN warehouse.dim_fulfillment_outcome o USING (fulfillment_outcome_key) WHERE f.is_shipping_cancelled IS DISTINCT FROM (o.delivery_status_source='Shipping canceled') OR f.late_delivery_risk_source IS DISTINCT FROM (CASE WHEN o.delivery_status_source='Late delivery' THEN 1 ELSE 0 END)) THEN
        RAISE EXCEPTION 'Source outcome / indicator mismatch';
    END IF;
    RAISE NOTICE 'PASS: source outcome counts and indicators';
    RAISE NOTICE 'INITIAL SNAPSHOT RECONCILIATION: PASS (aggregate and relationship tests only)';
END;
$test$;
COMMIT;
-- Phase 4 must additionally compare every source business ID and stored value
-- against core files, verify batch/staging counts/checksum, and test rerun stability.
