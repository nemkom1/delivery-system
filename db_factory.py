import config
from database import Database


def get_db(db_type: str = None) -> Database:
    kind = db_type or config.DB_TYPE
    if kind == "tinydb":
        from database_tinydb import TinyDBDatabase
        return TinyDBDatabase(config.TINYDB_PATH)
    from database import SQLiteDatabase
    return SQLiteDatabase(config.SQLITE_PATH)
