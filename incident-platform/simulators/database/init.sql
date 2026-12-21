-- Target A (Shop API) isolated PostgreSQL initialization.
-- Completely separate from the incident intelligence platform's internal database.

CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    sku VARCHAR(64) UNIQUE NOT NULL,
    name VARCHAR(200) NOT NULL,
    price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO products (sku, name, price_cents, stock_qty) VALUES
    ('SKU-1001', 'Express Parcel Label Roll', 1499, 250),
    ('SKU-1002', 'Thermal Barcode Scanner', 8999, 40),
    ('SKU-1003', 'Insulated Freight Box', 2450, 120),
    ('SKU-1004', 'Tamper-Evident Security Tape', 899, 500)
ON CONFLICT (sku) DO NOTHING;

INSERT INTO orders (product_id, quantity, status)
SELECT p.id, 2, 'completed'
FROM products p
WHERE p.sku = 'SKU-1001'
  AND NOT EXISTS (SELECT 1 FROM orders);

INSERT INTO orders (product_id, quantity, status)
SELECT p.id, 1, 'processing'
FROM products p
WHERE p.sku = 'SKU-1002'
  AND (SELECT COUNT(*) FROM orders) < 2;
