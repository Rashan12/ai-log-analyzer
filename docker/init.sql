-- Multi-Tenant Log Analyzer Database Initialization
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE loganalyzer_mt TO loganalyzer_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO loganalyzer_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO loganalyzer_user;

-- Set default privileges
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO loganalyzer_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO loganalyzer_user;

-- Success indicator
SELECT 'Database initialized successfully' as status;