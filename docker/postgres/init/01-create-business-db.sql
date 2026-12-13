-- 首次初始化 pgvector 实例时，同时创建业务库；已有数据卷不会重复执行。
CREATE DATABASE fastapiadmin;
GRANT ALL PRIVILEGES ON DATABASE fastapiadmin TO fastapiadmin;
