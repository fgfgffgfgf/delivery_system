# Быстрая доставка — Система учёта заказов

Внутреннее приложение для учёта заказов компании «Быстрая доставка».

## Технологический стек

| Компонент     | Технология                  |
|---------------|-----------------------------|
| Язык          | Python 3.8+                 |
| База данных   | SQLite (sqlite3)            |
| GUI           | Tkinter                     |
| CLI           | argparse                    |
| Тесты         | pytest + pytest-cov         |
| Экспорт       | JSON + XML (оба формата)    |
| Логирование   | logging (RotatingFileHandler)|

## Структура проекта

```
delivery_system/
├── main_cli.py        # CLI-точка входа (argparse)
├── main_gui.py        # GUI-точка входа (Tkinter)
├── database.py        # Работа с БД (SQLite)
├── models.py          # Классы Customer, Order, OrderItem
├── data_export.py     # Экспорт/импорт XML/JSON
├── logger_config.py   # Настройка логирования
├── tests/
│   ├── test_database.py
│   ├── test_models.py
│   └── test_export.py
├── logs/              # Папка для логов (создаётся автоматически)
├── data/              # Папка для БД  (создаётся автоматически)
├── requirements.txt
└── README.md
```

## Установка и запуск

### Установка зависимостей

```bash
pip install -r requirements.txt
```

### Запуск GUI

```bash
python main_gui.py
# или с указанием БД:
python main_gui.py --db my_database.db
```

### Запуск CLI

```bash
# Помощь
python main_cli.py --help

# Управление клиентами
python main_cli.py customers list
python main_cli.py customers add --name "Иван Петров" --phone "+79001234567" --address "Москва"
python main_cli.py customers edit 1 --name "Иван Иванов"
python main_cli.py customers delete 1

# Управление заказами
python main_cli.py orders list
python main_cli.py orders list --status новый
python main_cli.py orders list --from 2024-01-01 --to 2024-12-31
python main_cli.py orders add --customer-id 1 --date 2024-06-01 --status новый \
    --items "Яблоки:5:30" "Груши:2:50"
python main_cli.py orders show 1
python main_cli.py orders edit 1 --status выполнен
python main_cli.py orders delete 1

# Отчёты
python main_cli.py report status
python main_cli.py report top-customers
python main_cli.py report revenue --period month
python main_cli.py report revenue --period week
python main_cli.py report revenue --period day

# Экспорт
python main_cli.py export --format json --output orders.json
python main_cli.py export --format xml  --output orders.xml

# Импорт
python main_cli.py import --file orders.json
python main_cli.py import --file orders.xml
```

### Запуск тестов

```bash
# Из папки delivery_system:
pytest tests/ -v

# С отчётом о покрытии:
pytest tests/ -v --cov=. --cov-report=term-missing --ignore=tests
```

## Функциональность

### 1. Управление клиентами
- CRUD-операции (создание, чтение, редактирование, удаление)
- Поля: имя, телефон, адрес
- Защита от удаления клиента, у которого есть заказы

### 2. Управление заказами
- CRUD-операции
- Статусы: «новый», «в доставке», «выполнен», «отменён»
- Фильтрация по статусу и дате
- Список товаров с автоматическим расчётом суммы

### 3. Отчёты
- Количество заказов по статусам
- Топ-3 клиента по сумме заказов
- Общая выручка за период (день / неделя / месяц)

### 4. Экспорт / Импорт
- Поддержка JSON и XML (оба формата — бонус)
- Проверка корректности при импорте
- Некорректные записи пропускаются с предупреждением в логе

### 5. Логирование
- Файл: `logs/delivery.log` (ротация при превышении 1 МБ)
- Уровень файла: DEBUG; уровень консоли: INFO

## GUI — описание интерфейса

- **Главное окно**: список заказов (Treeview) с колонками: #, Дата, Клиент, Статус, Сумма, Товаров
- **Фильтр** по статусу с кнопками «Применить» / «Сбросить»
- **Кнопки**: Добавить заказ, Редактировать, Удалить, Клиенты, Показать отчёт, Экспорт, Импорт
- **Двойной клик** по строке — редактирование заказа
- **Окно клиентов**: отдельное окно с CRUD для клиентов
- **Диалог заказа**: выбор клиента из выпадающего списка, редактор товаров
- **Окно отчёта**: статистика по статусам, топ клиентов, выручка за периоды
