from contextlib import closing
from datetime import date, datetime
import hashlib
import hmac
import math
import os
import secrets
import sqlite3

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', os.urandom(32))

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'facts.db')
MAX_FACT_LENGTH = 500
MAX_AUTHOR_LENGTH = 60
MAX_SOURCE_LENGTH = 200
PER_PAGE = 9
MAX_API_PER_PAGE = 50
CATEGORIES = ['Наука', 'История', 'IT', 'Космос', 'Природа', 'Разное']
DEFAULT_AUTHOR = 'Аноним'
DEFAULT_CATEGORY = 'Разное'
RU_MONTHS = [
    '', 'янв', 'фев', 'мар', 'апр', 'май', 'июн',
    'июл', 'авг', 'сен', 'окт', 'ноя', 'дек',
]


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with closing(get_connection()) as conn:
        conn.execute(
            '''
            CREATE TABLE IF NOT EXISTS facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                author TEXT NOT NULL DEFAULT 'Аноним',
                category TEXT NOT NULL DEFAULT 'Разное',
                likes INTEGER NOT NULL DEFAULT 0,
                source TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            '''
        )
        existing_columns = {
            row['name'] for row in conn.execute('PRAGMA table_info(facts)').fetchall()
        }
        migrations = [
            ('author', "ALTER TABLE facts ADD COLUMN author TEXT NOT NULL DEFAULT 'Аноним'"),
            ('category', "ALTER TABLE facts ADD COLUMN category TEXT NOT NULL DEFAULT 'Разное'"),
            ('likes', 'ALTER TABLE facts ADD COLUMN likes INTEGER NOT NULL DEFAULT 0'),
            ('source', 'ALTER TABLE facts ADD COLUMN source TEXT'),
            ('created_at', 'ALTER TABLE facts ADD COLUMN created_at TIMESTAMP'),
        ]
        for column_name, sql in migrations:
            if column_name not in existing_columns:
                conn.execute(sql)
                if column_name == 'created_at':
                    conn.execute(
                        'UPDATE facts SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL'
                    )
        conn.commit()


def get_liked_ids():
    raw_ids = session.get('liked_facts', [])
    return {int(fid) for fid in raw_ids if isinstance(fid, int) or str(fid).isdigit()}


def get_admin_password():
    return os.environ.get('ADMIN_PASSWORD', '')


def get_csrf_token():
    token = session.get('csrf_token')
    if not token:
        token = secrets.token_urlsafe(32)
        session['csrf_token'] = token
    return token


def validate_csrf():
    expected = session.get('csrf_token', '')
    provided = request.form.get('csrf_token', '')
    if not expected or not provided or not hmac.compare_digest(expected, provided):
        abort(403)


def parse_positive_int(raw_value, default=1):
    try:
        return max(1, int(raw_value))
    except (TypeError, ValueError):
        return default


def query_facts(conn, q='', category='', sort='new', page=1, per_page=PER_PAGE, ids=None):
    clauses = []
    params = []

    if ids is not None:
        if not ids:
            return [], 0, 1, 1
        placeholders = ', '.join('?' for _ in ids)
        clauses.append(f'id IN ({placeholders})')
        params.extend(ids)

    if q:
        clauses.append('(text LIKE ? OR author LIKE ?)')
        pattern = f'%{q}%'
        params.extend([pattern, pattern])

    if category:
        clauses.append('category = ?')
        params.append(category)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    order_sql = 'likes DESC, id DESC' if sort == 'top' else 'id DESC'

    total = conn.execute(
        f'SELECT COUNT(*) FROM facts {where_sql}',
        params,
    ).fetchone()[0]

    total_pages = max(1, math.ceil(total / per_page))
    page = min(page, total_pages)
    offset = (page - 1) * per_page

    rows = conn.execute(
        f'''
        SELECT id, text, author, category, likes, source, created_at
        FROM facts
        {where_sql}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        ''',
        [*params, per_page, offset],
    ).fetchall()

    return rows, total, page, total_pages


def get_fact_of_the_day(conn):
    total = conn.execute('SELECT COUNT(*) FROM facts').fetchone()[0]
    if total == 0:
        return None
    day_seed = date.today().isoformat().encode('utf-8')
    digest = hashlib.sha256(day_seed).hexdigest()
    offset = int(digest, 16) % total
    return conn.execute(
        '''
        SELECT id, text, author, category, likes, source, created_at
        FROM facts
        ORDER BY id ASC
        LIMIT 1 OFFSET ?
        ''',
        (offset,),
    ).fetchone()


def serialize_fact(row):
    return {
        'id': row['id'],
        'text': row['text'],
        'author': row['author'],
        'category': row['category'],
        'likes': row['likes'],
        'source': row['source'],
        'created_at': row['created_at'],
        'formatted_date': format_date(row['created_at']),
        'url': url_for('fact_detail', fact_id=row['id']),
        'like_url': url_for('toggle_like', fact_id=row['id']),
    }


@app.template_filter('format_date')
def format_date(value, with_time=False):
    if not value:
        return ''
    text = str(value).strip()
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
        try:
            dt = datetime.strptime(text[:19], fmt)
            date_str = f'{dt.day} {RU_MONTHS[dt.month]} {dt.year}'
            if with_time:
                return f'{date_str} · {dt.strftime("%H:%M")}'
            return date_str
        except ValueError:
            continue
    return text


@app.template_filter('facts_word')
def facts_word(count):
    n = abs(int(count)) % 100
    n1 = n % 10
    if 10 < n < 20:
        return 'фактов'
    if 1 < n1 < 5:
        return 'факта'
    if n1 == 1:
        return 'факт'
    return 'фактов'


@app.template_filter('is_http_url')
def is_http_url(value):
    if not value:
        return False
    lower = str(value).strip().lower()
    return lower.startswith('http://') or lower.startswith('https://')


init_db()


@app.route('/')
def main():
    q = request.args.get('q', '').strip()
    selected_category = request.args.get('category', '').strip()
    if selected_category not in CATEGORIES:
        selected_category = ''

    sort = request.args.get('sort', 'new').strip().lower()
    if sort not in ('new', 'top'):
        sort = 'new'

    page = parse_positive_int(request.args.get('page', 1), default=1)

    with closing(get_connection()) as conn:
        facts, total, page, total_pages = query_facts(
            conn,
            q=q,
            category=selected_category,
            sort=sort,
            page=page,
            per_page=PER_PAGE,
        )
        fact_of_day = get_fact_of_the_day(conn)

    return render_template(
        'index.html',
        facts=facts,
        fact_of_day=fact_of_day,
        categories=CATEGORIES,
        q=q,
        selected_category=selected_category,
        sort=sort,
        page=page,
        total_pages=total_pages,
        total=total,
        liked_ids=get_liked_ids(),
    )


@app.route('/post', methods=['GET', 'POST'])
def posts():
    if request.method == 'POST':
        text = request.form.get('fact', '').strip()
        author = request.form.get('author', '').strip() or DEFAULT_AUTHOR
        category = request.form.get('category', DEFAULT_CATEGORY).strip()
        source = request.form.get('source', '').strip() or None
        if category not in CATEGORIES:
            category = DEFAULT_CATEGORY

        if not text:
            flash('Факт не может быть пустым.', 'error')
            return redirect(url_for('posts'))
        if len(text) > MAX_FACT_LENGTH:
            flash(f'Факт не должен превышать {MAX_FACT_LENGTH} символов.', 'error')
            return redirect(url_for('posts'))
        if len(author) > MAX_AUTHOR_LENGTH:
            flash(f'Имя автора не должно превышать {MAX_AUTHOR_LENGTH} символов.', 'error')
            return redirect(url_for('posts'))
        if source and len(source) > MAX_SOURCE_LENGTH:
            flash(f'Источник не должен превышать {MAX_SOURCE_LENGTH} символов.', 'error')
            return redirect(url_for('posts'))

        with closing(get_connection()) as conn:
            conn.execute(
                'INSERT INTO facts (text, author, category, source) VALUES (?, ?, ?, ?)',
                (text, author, category, source),
            )
            conn.commit()

        flash('Факт добавлен', 'success')
        return redirect(url_for('main'))

    return render_template(
        'post.html',
        categories=CATEGORIES,
        max_length=MAX_FACT_LENGTH,
        max_author_length=MAX_AUTHOR_LENGTH,
        max_source_length=MAX_SOURCE_LENGTH,
    )


@app.route('/fact/<int:fact_id>')
def fact_detail(fact_id):
    with closing(get_connection()) as conn:
        fact = conn.execute(
            'SELECT id, text, author, category, likes, source, created_at FROM facts WHERE id = ?',
            (fact_id,),
        ).fetchone()
    if fact is None:
        abort(404)
    return render_template(
        'fact.html',
        fact=fact,
        liked=fact['id'] in get_liked_ids(),
    )


@app.route('/random')
def random_fact():
    with closing(get_connection()) as conn:
        row = conn.execute('SELECT id FROM facts ORDER BY RANDOM() LIMIT 1').fetchone()
    if row is None:
        flash('Пока нет ни одного факта — добавьте первый!', 'error')
        return redirect(url_for('posts'))
    return redirect(url_for('fact_detail', fact_id=row['id']))


@app.route('/fact/<int:fact_id>/like', methods=['POST'])
def toggle_like(fact_id):
    with closing(get_connection()) as conn:
        exists = conn.execute('SELECT id FROM facts WHERE id = ?', (fact_id,)).fetchone()
        if exists is None:
            return jsonify({'error': 'Факт не найден'}), 404

        liked_list = list(get_liked_ids())
        if fact_id in liked_list:
            liked_list.remove(fact_id)
            conn.execute('UPDATE facts SET likes = MAX(0, likes - 1) WHERE id = ?', (fact_id,))
            liked = False
        else:
            liked_list.append(fact_id)
            conn.execute('UPDATE facts SET likes = likes + 1 WHERE id = ?', (fact_id,))
            liked = True

        conn.commit()
        likes = conn.execute('SELECT likes FROM facts WHERE id = ?', (fact_id,)).fetchone()['likes']

    session['liked_facts'] = liked_list
    session.modified = True
    return jsonify({'id': fact_id, 'likes': likes, 'liked': liked})


# --- REST API ---

@app.route('/api/facts')
def api_facts():
    q = request.args.get('q', '').strip()
    category = request.args.get('category', '').strip()
    if category not in CATEGORIES:
        category = ''

    sort = request.args.get('sort', 'new').strip().lower()
    if sort not in ('new', 'top'):
        sort = 'new'

    page = parse_positive_int(request.args.get('page', 1), default=1)
    per_page = min(
        MAX_API_PER_PAGE,
        parse_positive_int(request.args.get('per_page', PER_PAGE), default=PER_PAGE),
    )

    ids_param = request.args.get('ids')
    ids = None
    if ids_param is not None:
        ids = []
        for token in ids_param.split(','):
            token = token.strip()
            if token.isdigit():
                ids.append(int(token))
        ids = ids[:MAX_API_PER_PAGE]

    with closing(get_connection()) as conn:
        rows, total, page, total_pages = query_facts(
            conn,
            q=q,
            category=category,
            sort=sort,
            page=page,
            per_page=per_page,
            ids=ids,
        )

    liked_ids = get_liked_ids()
    items = []
    for row in rows:
        item = serialize_fact(row)
        item['liked'] = row['id'] in liked_ids
        items.append(item)

    return jsonify(
        {
            'items': items,
            'page': page,
            'per_page': per_page,
            'total': total,
            'total_pages': total_pages,
        }
    )


@app.route('/api/facts/random')
def api_random_fact():
    with closing(get_connection()) as conn:
        row = conn.execute(
            'SELECT id, text, author, category, likes, source, created_at FROM facts ORDER BY RANDOM() LIMIT 1'
        ).fetchone()
    if row is None:
        return jsonify({'error': 'База фактов пуста'}), 404
    data = serialize_fact(row)
    data['liked'] = row['id'] in get_liked_ids()
    return jsonify(data)


@app.route('/api/facts/<int:fact_id>')
def api_fact_detail(fact_id):
    with closing(get_connection()) as conn:
        row = conn.execute(
            'SELECT id, text, author, category, likes, source, created_at FROM facts WHERE id = ?',
            (fact_id,),
        ).fetchone()
    if row is None:
        return jsonify({'error': 'Факт не найден'}), 404
    data = serialize_fact(row)
    data['liked'] = row['id'] in get_liked_ids()
    return jsonify(data)


# --- Admin ---

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    admin_password = get_admin_password()
    if not admin_password:
        return render_template('admin_disabled.html'), 403

    csrf_token = get_csrf_token()

    if not session.get('is_admin'):
        if request.method == 'POST':
            validate_csrf()
            password = request.form.get('password', '')
            if password and hmac.compare_digest(password, admin_password):
                session['is_admin'] = True
                session.modified = True
                flash('Вход в админ-панель выполнен.', 'success')
                return redirect(url_for('admin'))
            flash('Неверный пароль.', 'error')
            return render_template('admin_login.html', csrf_token=csrf_token), 401
        return render_template('admin_login.html', csrf_token=csrf_token)

    with closing(get_connection()) as conn:
        total_facts = conn.execute('SELECT COUNT(*) FROM facts').fetchone()[0]
        total_likes = conn.execute('SELECT COALESCE(SUM(likes), 0) FROM facts').fetchone()[0]
        raw_cat_counts = {
            row['category']: row['cnt']
            for row in conn.execute(
                'SELECT category, COUNT(*) AS cnt FROM facts GROUP BY category'
            ).fetchall()
        }
        category_stats = [(cat, raw_cat_counts.get(cat, 0)) for cat in CATEGORIES]
        top_facts = conn.execute(
            '''
            SELECT id, text, author, category, likes, created_at
            FROM facts
            ORDER BY likes DESC, id DESC
            LIMIT 5
            '''
        ).fetchall()
        all_facts = conn.execute(
            '''
            SELECT id, text, author, category, likes, source, created_at
            FROM facts
            ORDER BY id DESC
            '''
        ).fetchall()

    return render_template(
        'admin.html',
        total_facts=total_facts,
        total_likes=total_likes,
        category_stats=category_stats,
        top_facts=top_facts,
        all_facts=all_facts,
        csrf_token=csrf_token,
    )


@app.route('/admin/logout', methods=['POST'])
def admin_logout():
    if not get_admin_password():
        return render_template('admin_disabled.html'), 403
    validate_csrf()
    session.pop('is_admin', None)
    session.modified = True
    flash('Вы вышли из админ-панели.', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/facts/<int:fact_id>/delete', methods=['POST'])
def admin_delete_fact(fact_id):
    if not get_admin_password() or not session.get('is_admin'):
        abort(403)
    validate_csrf()
    with closing(get_connection()) as conn:
        cursor = conn.execute('DELETE FROM facts WHERE id = ?', (fact_id,))
        conn.commit()
    if cursor.rowcount:
        flash(f'Факт #{fact_id} удалён.', 'success')
    else:
        flash(f'Факт #{fact_id} не найден.', 'error')
    return redirect(url_for('admin'))


@app.route('/about')
def about():
    return render_template('about.html', categories=CATEGORIES)


@app.errorhandler(404)
def page_not_found(_error):
    return render_template('404.html'), 404


if __name__ == '__main__':
    debug = os.environ.get('FLASK_DEBUG', '').lower() in ('1', 'true', 'yes', 'on')
    app.run(debug=debug)
