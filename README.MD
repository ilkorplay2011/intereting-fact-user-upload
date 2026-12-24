# Факты обо всём (Interesting Fact User Upload)

Веб-приложение на **Flask + SQLite** в тёмном редакционном стиле для публикации и чтения интересных фактов с категориями, источниками, фактом дня, закладками, REST API и простой админ-панелью.

---

## Возможности

- **Каталог фактов** (`/`) — 3-колоночная сетка карточек на CSS Grid, пагинация по 9 записей на страницу.
- **Факт дня** — спокойная карточка над сеткой на главной, детерминированно выбираемая по текущей дате (меняется раз в сутки).
- **Поиск, фильтры и сортировка** — поиск по тексту и автору (`?q=...`), фильтр по категориям (`Наука`, `История`, `IT`, `Космос`, `Природа`, `Разное`), сортировка (`?sort=new|top`).
- **Источник факта** — необязательное поле `source` (до 200 символов); ссылки `http://`/`https://` выводятся кликабельными (`target="_blank" rel="noopener noreferrer"`), остальное — текстом.
- **Закладки в браузере** — сохранение понравившихся фактов в `localStorage` без регистрации и фильтр «Сохранённые» на главной.
- **Лайки без перезагрузки** (`POST /fact/<id>/like`) — AJAX (`fetch`) с защитой от накрутки в рамках сессии (повторный клик снимает лайк).
- **Страница факта и OpenGraph** (`/fact/<id>`, `/random`) — отдельная страница с кнопками лайка, закладки и копирования, а также мета-тегами `og:title`, `og:description`, `og:type` и `twitter:card` для красивых превью в Telegram/Discord.
- **Добавление фактов** (`/post`) — категория, необязательный автор (`Аноним`), необязательный источник, живой счётчик символов (`0 / 500`), серверная валидация, PRG-паттерн и Flask `flash`.
- **REST API** — JSON-эндпоинты `/api/facts`, `/api/facts/random` и `/api/facts/<id>`.
- **Админ-панель** (`/admin`) — вход по паролю из `ADMIN_PASSWORD` (`hmac.compare_digest`), CSRF-защита POST-форм, статистика (всего фактов, по категориям, топ-5 по лайкам) и удаление фактов с подтверждением.
- **Безопасная миграция БД** — автоматическое обновление старой схемы `facts.db` через `PRAGMA table_info` и `ALTER TABLE` без потери данных.

---

## REST API

| Метод и маршрут | Описание |
| --- | --- |
| `GET /api/facts` | Список фактов в JSON. Параметры: `q`, `category`, `sort=new\|top`, `page`, `per_page` (до 50), `ids` (через запятую). |
| `GET /api/facts/random` | Один случайный факт в JSON (`404`, если база пуста). |
| `GET /api/facts/<id>` | Один факт по ID в JSON (`404`, если не найден). |

Пример ответа `GET /api/facts?category=IT&per_page=5`:

```json
{
  "items": [
    {
      "id": 1,
      "text": "Первая веб-камера в Кембридже следила за кофейником.",
      "author": "Илья",
      "category": "IT",
      "likes": 12,
      "source": "https://en.wikipedia.org/wiki/Trojan_Room_coffee_pot",
      "created_at": "2026-12-24 12:00:00",
      "formatted_date": "24 дек 2026",
      "url": "/fact/1",
      "like_url": "/fact/1/like",
      "liked": false
    }
  ],
  "page": 1,
  "per_page": 5,
  "total": 1,
  "total_pages": 1
}
```

---

## Структура проекта

```text
intereting-fact-user-upload/
├── main.py                # Flask-приложение, маршруты, REST API, /admin и SQLite
├── requirements.txt       # Зависимости проекта (Flask)
├── .env.example           # Пример переменных окружения
├── static/
│   ├── style.css          # Тёмная редакционная тема и адаптивная сетка
│   └── app.js             # Лайки (fetch), закладки (localStorage), копирование, счётчик
├── templates/
│   ├── base.html          # Общий каркас, OpenGraph-мета, шапка, flash, футер
│   ├── index.html         # Главная, Факт дня, поиск, фильтры, закладки, пагинация
│   ├── post.html          # Форма добавления факта (с полем источника)
│   ├── fact.html          # Страница одного факта с OpenGraph-превью
│   ├── about.html         # Страница «О проекте»
│   ├── admin.html         # Админ-панель: статистика и модерация
│   ├── admin_login.html   # Форма входа в админ-панель
│   ├── admin_disabled.html# Заглушка 403, если ADMIN_PASSWORD не задан
│   └── 404.html           # Страница ошибки 404
├── .gitignore
└── README.MD
```

---

## Запуск локально

### Требования

- Python 3.8+
- Flask (из `requirements.txt`)

### Установка и запуск

1. Клонируйте репозиторий:

```bash
git clone https://github.com/ilkorplay2011/intereting-fact-user-upload.git
cd intereting-fact-user-upload
```

2. Создайте и активируйте виртуальное окружение:

Linux/macOS:

```bash
python3 -m venv venv
source venv/bin/activate
```

Windows CMD:

```bat
python -m venv venv
venv\Scripts\activate
```

3. Установите зависимости:

```bash
pip install -r requirements.txt
```

4. Запустите приложение:

```bash
python main.py
```

### Переменные окружения

См. `.env.example`:

- `FLASK_DEBUG=1` — режим отладки.
- `FLASK_SECRET_KEY` — секретный ключ для подписи сессий Flask (рекомендуется задать в продакшене).
- `ADMIN_PASSWORD` — пароль для входа в `/admin`. Если переменная не задана, админ-панель отключена и возвращает `403`.
