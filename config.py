import os

# "sqlite" или "tinydb"
DB_TYPE = os.environ.get("DELIVERY_DB", "sqlite")

SQLITE_PATH = os.path.join(os.path.dirname(__file__), "data", "delivery.db")
TINYDB_PATH = os.path.join(os.path.dirname(__file__), "data", "tinydb.json")
LOG_PATH = os.path.join(os.path.dirname(__file__), "logs", "app.log")

VALID_STATUSES = ("новый", "в доставке", "выполнен", "отменён")
