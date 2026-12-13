-- DBOS 系统库：与业务库隔离；仅首次初始化数据卷时执行。
SELECT 'CREATE DATABASE fastapiadmin_dbos OWNER fastapiadmin'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'fastapiadmin_dbos')\gexec
