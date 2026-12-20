# CourierDeliverySystem (CityExpress Pro)

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-Tkinter-4B8BBE)](https://docs.python.org/3/library/tkinter.html)
[![Database](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-stdlib%20only-blueviolet)](requirements.txt)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Настольное приложение на Python и Tkinter (только стандартная библиотека) для управления курьерской службой доставки. Поддерживает два режима работы — **Диспетчер (Администратор)** и **Курьер** — с локальной базой SQLite и историей статусов заказов.

## Скриншоты

### Панель диспетчера (администратора)
![Панель диспетчера](docs/screenshots/admin-dashboard.png)

### Личный кабинет курьера
![Кабинет курьера](docs/screenshots/courier-dashboard.png)

## Основные возможности

### Для диспетчера (администратора)
- **Панель статистики**: выручка по доставленным заказам, количество выполненных доставок и число курьеров онлайн (обновляется автоматически после изменений).
- **Управление заказами**: создание, редактирование, удаление, фильтрация по статусам (`Новый`, `Назначен`, `В работе`, `Доставлен`), контроль корректности цены (`>= 0`) и фиксация `completed_at`.
- **База курьеров**: просмотр зон, статуса смены (Online/Offline), рейтинга, активных заказов и баланса; контекстное меню для выплаты зарплаты, редактирования профиля и увольнения (активные заказы возвращаются в пул, доставленные сохраняют историю).
- **Экспорт в CSV**: выгрузка заказов в UTF-8 BOM CSV (разделитель `;`) с 11 согласованными русскоязычными столбцами.

### Для курьера
- **Личный кабинет**: просмотр баланса, рейтинга и переключение статуса смены (Online/Offline).
- **Работа с заказами**: просмотр доступных заказов в своей зоне (`Зона А` / `Зона Б`), атомарное взятие заказа в работу, смена статусов (`Назначен` → `В работе` → `Доставлен`).
- **Начисление оплаты**: 40% от стоимости заказа начисляется на баланс курьера строго один раз при переходе в статус `Доставлен`.

### Безопасность и целостность
- Хеширование паролей через **PBKDF2-HMAC-SHA256** с индивидуальной солью (сохранена совместимость при проверке старых SHA-256 хешей).
- Включённый `PRAGMA foreign_keys = ON` и каскадное удаление `status_history`.
- Проверка секретного кода диспетчера через `hmac.compare_digest`.

## Технологический стек

- **Язык**: Python 3.10+
- **Интерфейс**: Tkinter (`ttk`, тема `clam`)
- **База данных**: SQLite (файл `delivery.db` создаётся автоматически рядом с `courier_coursework.py`)
- **Сторонние зависимости**: отсутствуют (только стандартная библиотека Python)
- **Тестирование**: `unittest`

## Структура проекта

```text
CourierDeliverySystem/
├── courier_coursework.py   # Основное приложение (репозиторий SQLite, GUI диспетчера и курьера)
├── create_db_mssql.sql     # Справочный DDL-скрипт для MS SQL Server (не используется в runtime)
├── tests/
│   └── test_courier.py     # Модульные тесты репозитория, PBKDF2, защиты от двойных начислений и CSV
├── docs/
│   └── screenshots/        # Скриншоты интерфейса приложения
├── requirements.txt        # Пустой манифест (только stdlib)
├── LICENSE                 # Лицензия MIT
├── .gitignore
└── .gitattributes
```

> Примечание: `create_db_mssql.sql` — справочный скрипт структуры БД для MS SQL Server; приложение на Python использует исключительно локальную базу SQLite.

## Установка и запуск

1. Клонируйте репозиторий:
   ```bash
   git clone https://github.com/Crown350/CourierDeliverySystem.git
   cd CourierDeliverySystem
   ```

2. (Опционально) Создайте и активируйте виртуальное окружение:
   ```bash
   # Windows (PowerShell)
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1

   # Linux / macOS
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Запустите приложение:
   ```bash
   python courier_coursework.py
   ```

При первом запуске автоматически создаётся база данных `delivery.db` с тестовыми курьерами, заказами и учётной записью администратора.

## Демонстрационные учётные записи

| Роль | Логин | Пароль |
| :--- | :--- | :--- |
| Диспетчер (Администратор) | `admin` | `admin` |
| Курьер (пример) | `courier1`..`courier10` | `123` |

## Конфигурация

Секретный код для регистрации новых диспетчеров задаётся через переменную окружения `ADMIN_SECRET` (значение по умолчанию для локальной демонстрации — `admin`):

```powershell
# Windows (PowerShell)
$env:ADMIN_SECRET="your_secure_code"
python courier_coursework.py
```

```bash
# Linux / macOS
export ADMIN_SECRET="your_secure_code"
python3 courier_coursework.py
```

## Тестирование

Запуск модульных тестов:

```bash
python -m unittest discover -s tests -v
```

Проверка синтаксиса:

```bash
python -m py_compile courier_coursework.py tests/test_courier.py
```

## Лицензия

Проект распространяется под лицензией [MIT](LICENSE).
