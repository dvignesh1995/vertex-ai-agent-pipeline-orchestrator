-- ============================================================
-- BigQuery Setup: demo_product_agent.products
-- ============================================================
-- Run with:  bq query --use_legacy_sql=false < infra/bigquery_setup.sql

-- 1. Create dataset
CREATE SCHEMA IF NOT EXISTS `demo_product_agent`
OPTIONS (
  description = 'Dataset for the product analysis agent demo',
  location = 'US'
);

-- 2. Create products table
CREATE TABLE IF NOT EXISTS `demo_product_agent.products` (
  product_id    INT64     NOT NULL,
  product_name  STRING    NOT NULL,
  category      STRING    NOT NULL,
  price         FLOAT64   NOT NULL,
  stock         INT64     NOT NULL,
  last_updated  DATE      NOT NULL
);

-- 3. Upsert synthetic product rows (idempotent — safe to re-run)
MERGE `demo_product_agent.products` AS target
USING (
  SELECT * FROM UNNEST([
    STRUCT<product_id INT64, product_name STRING, category STRING, price FLOAT64, stock INT64, last_updated DATE>(
      1,  'alpha-toothpaste',   'oral-care',       1.29,  200, DATE '2026-03-01'),
    (2,  'beta-soap',          'personal-care',   1.69,  140, DATE '2026-03-01'),
    (3,  'gamma-shampoo',      'hair-care',       3.49,  85,  DATE '2026-02-28'),
    (4,  'delta-conditioner',  'hair-care',       4.29,  60,  DATE '2026-02-28'),
    (5,  'epsilon-lotion',     'skin-care',       5.99,  110, DATE '2026-03-02'),
    (6,  'zeta-sunscreen',     'skin-care',       7.49,  75,  DATE '2026-03-02'),
    (7,  'eta-mouthwash',      'oral-care',       2.99,  180, DATE '2026-03-01'),
    (8,  'theta-deodorant',    'personal-care',   3.99,  95,  DATE '2026-02-27'),
    (9,  'iota-face-wash',     'skin-care',       4.49,  130, DATE '2026-03-03'),
    (10, 'kappa-hand-cream',   'skin-care',       2.79,  160, DATE '2026-03-03')
  ])
) AS source
ON target.product_id = source.product_id
WHEN MATCHED THEN
  UPDATE SET
    product_name = source.product_name,
    category     = source.category,
    price        = source.price,
    stock        = source.stock,
    last_updated = source.last_updated
WHEN NOT MATCHED THEN
  INSERT (product_id, product_name, category, price, stock, last_updated)
  VALUES (source.product_id, source.product_name, source.category, source.price, source.stock, source.last_updated);
