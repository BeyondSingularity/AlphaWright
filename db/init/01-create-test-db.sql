-- Provision the dedicated test database in the dev Postgres, so the test suite
-- (create_all / drop_all + per-test transaction rollback) never touches dev data.
CREATE DATABASE alphawright_test;
