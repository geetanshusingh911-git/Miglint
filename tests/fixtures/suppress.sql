BEGIN; -- miglint:ignore PG010 maintenance window
LOCK TABLE orders IN SHARE MODE; END;
