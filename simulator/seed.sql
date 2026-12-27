\getenv rows SEED_ROWS
CREATE TABLE users(id int primary key);
INSERT INTO users SELECT generate_series(1,1000);
CREATE TABLE orders(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, user_id int, amount integer DEFAULT 50);
INSERT INTO orders(user_id) SELECT 1+(i%1000) FROM generate_series(1,:'rows'::integer) i;
ANALYZE orders;
CREATE TABLE miglint_marker AS SELECT 'miglint-v1'::text AS tag, count(*) AS dataset FROM orders;

