SET lock_timeout='2s'; ALTER TABLE orders ADD CHECK(user_id>0) NOT VALID;
