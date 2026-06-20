# Система учёта заказов «Быстрая доставка»

Внутреннее приложение для управления клиентами, заказами, отчётами и экспортом данных.

## Технологический стек

| Компонент | Технология |
|---|---|
| Язык | Python 3.8+ |
| БД | SQLite (по умолчанию) или TinyDB |
| GUI | Tkinter |
| CLI | argparse |
| Экспорт | XML + JSON |
| Тесты | pytest |
| Логирование | logging |

---

## Установка

```bash
pip install -r requirements.txt
```

> Все остальные зависимости (sqlite3, tkinter, json, xml, argparse) входят в стандартную библиотеку Python.

---

## Выбор базы данных

Откройте [config.py](config.py) и измените `DB_TYPE`:

```python
DB_TYPE = "sqlite"   # или "tinydb"
```

Либо передайте флаг прямо в CLI:

```bash
python main_cli.py --db tinydb report --period month
```

---

## Запуск CLI

```bash
# Отчёт
python main_cli.py report --period day
python main_cli.py report --period week
python main_cli.py report --period month

# Экспорт заказов
python main_cli.py export --file orders_backup.json
python main_cli.py export --file orders_backup.xml

# Импорт заказов
python main_cli.py import --file orders_backup.json
python main_cli.py import --file orders_backup.xml

# Управление клиентами
python main_cli.py customers list
python main_cli.py customers add --name "Иван Иванов" --phone "+79001234567" --address "ул. Ленина, 1"
python main_cli.py customers edit --id 1 --phone "+79009999999"
python main_cli.py customers delete --id 1

# Управление заказами
python main_cli.py orders list
python main_cli.py orders list --status новый
python main_cli.py orders list --date-from 2025-01-01 --date-to 2025-12-31
python main_cli.py orders add --customer-id 1 --date 2025-06-15 --status новый
python main_cli.py orders edit --id 1 --status выполнен
python main_cli.py orders delete --id 1
```

---

## Запуск GUI

```bash
python main_gui.py
```

**Функции GUI:**
- Вкладка **Заказы**: список с фильтром по статусу и датам, кнопки «Добавить», «Редактировать», «Удалить», «Показать отчёт»
- Вкладка **Клиенты**: полный CRUD
- Меню **Файл → Экспортировать / Импортировать** — диалог выбора формата (JSON / XML)
- Кнопка **«Показать отчёт»** — статистика в отдельном окне

---

## Запуск тестов

```bash
# Все тесты
pytest tests/ -v

# С отчётом о покрытии
pytest tests/ -v --cov=. --cov-report=term-missing
```

---

## Структура проекта

```
delivery_system/
├── config.py            # Настройки (DB_TYPE, пути к файлам)
├── logger_config.py     # Конфигурация логирования
├── models.py            # Dataclass-модели: Customer, Order, OrderItem
├── database.py          # Абстрактный класс Database + SQLiteDatabase
├── database_tinydb.py   # TinyDBDatabase
├── db_factory.py        # Фабрика: get_db() → нужная реализация
├── data_export.py       # Экспорт/импорт JSON и XML
├── main_cli.py          # CLI (argparse)
├── main_gui.py          # GUI (Tkinter)
├── tests/
│   ├── conftest.py      # pytest-фикстуры
│   ├── test_database.py # Тесты CRUD и отчётов
│   ├── test_models.py   # Тесты валидации моделей
│   └── test_export.py   # Тесты экспорта/импорта
├── logs/                # Лог-файлы (app.log)
├── data/                # Файлы БД (delivery.db, tinydb.json)
└── requirements.txt
```

---

## Логирование

Логи записываются в `logs/app.log` (уровень DEBUG) и выводятся в консоль (уровень INFO).
Формат: `2025-06-01 12:00:00 [INFO] database: SQLite БД подключена: data/delivery.db`
