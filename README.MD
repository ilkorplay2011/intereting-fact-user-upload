# Interesting Fact User Upload

Простое Flask-приложение, позволяющее пользователям добавлять интересные факты и просматривать их.

---

## Описание

Пользователи могут отправлять факты через форму на странице `/post`, а на главной странице `/` отображается список всех добавленных фактов. Данные хранятся локально в базе данных SQLite (`facts.db`, таблица `facts`: `id`, `text`, `created_at`). Реализованы валидация ввода (проверка на пустую строку и лимит 500 символов), паттерн PRG (Post/Redirect/Get) и уведомления через Flask `flash`.

---

## Запуск проекта локально

### Требования

- Python 3.8+
- Зависимости из `requirements.txt` (Flask)

### Установка

1. Клонируйте репозиторий:

```bash
git clone https://github.com/ilkorplay2011/intereting-fact-user-upload.git
cd intereting-fact-user-upload
```

2. Создайте виртуальное окружение и активируйте его:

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

Для включения режима отладки задайте переменную окружения `FLASK_DEBUG=1`:

```bash
FLASK_DEBUG=1 python main.py
```
