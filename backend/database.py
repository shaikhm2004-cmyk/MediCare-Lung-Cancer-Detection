"""MySQL connection helpers. All credentials come from environment variables."""
import mysql.connector
from mysql.connector import pooling
from app.config import settings

_pool = None

def get_pool():
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name='medicare_pool', pool_size=5,
            host=settings.DB_HOST, port=settings.DB_PORT,
            user=settings.DB_USER, password=settings.DB_PASSWORD,
            database=settings.DB_NAME, autocommit=False,
        )
    return _pool

def get_db_connection():
    return get_pool().get_connection()
