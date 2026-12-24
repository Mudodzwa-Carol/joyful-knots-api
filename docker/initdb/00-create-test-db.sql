-- Runs once, the first time the database container starts with an empty volume.
-- The main database (jk_dev) is created automatically from POSTGRES_DB;
-- this adds a separate database for the tests, which wipe whatever they use.
CREATE DATABASE jk_test;
