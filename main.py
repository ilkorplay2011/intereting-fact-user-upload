from contextlib import closing
from datetime import datetime
import math
import os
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

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', os.urandom(32))

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'facts.db')
MAX_FACT_LENGTH = 500
MAX_AUTHOR_LENGTH = 60
PER_PAGE = 9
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

    try:
        page = max(1, int(request.args.get('page', 1)))
    except (TypeError, ValueError):
        page = 1

    clauses = []
    params = []

    if q:
        clauses.append('(text LIKE ? OR author LIKE ?)')
        pattern = f'%{q}%'
        params.extend([pattern, pattern])

    if selected_category:
        clauses.append('category = ?')
        params.append(selected_category)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ''
    order_sql = 'likes DESC, id DESC' if sort == 'top' else 'id DESC'

    with closing(get_connection()) as conn:
        total = conn.execute(
            f'SELECT COUNT(*) FROM facts {where_sql}',
            params,
        ).fetchone()[0]

        total_pages = max(1, math.ceil(total / PER_PAGE))
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * PER_PAGE

        facts = conn.execute(
            f'''
            SELECT id, text, author, category, likes, created_at
            FROM facts
            {where_sql}
            ORDER BY {order_sql}
            LIMIT ? OFFSET ?
            ''',
            [*params, PER_PAGE, offset],
        ).fetchall()

    return render_template(
        'index.html',
        facts=facts,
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

        with closing(get_connection()) as conn:
            conn.execute(
                'INSERT INTO facts (text, author, category) VALUES (?, ?, ?)',
                (text, author, category),
            )
            conn.commit()

        flash('Факт добавлен', 'success')
        return redirect(url_for('main'))

    return render_template(
        'post.html',
        categories=CATEGORIES,
        max_length=MAX_FACT_LENGTH,
        max_author_length=MAX_AUTHOR_LENGTH,
    )


@app.route('/fact/<int:fact_id>')
def fact_detail(fact_id):
    with closing(get_connection()) as conn:
        fact = conn.execute(
            'SELECT id, text, author, category, likes, created_at FROM facts WHERE id = ?',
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


@app.route('/about')
def about():
    return render_template('about.html', categories=CATEGORIES)


@app.errorhandler(404)
def page_not_found(_error):
    return render_template('404.html'), 404


if __name__ == '__main__':
    debug = os.environ.get('FLASK_DEBUG', '').lower() in ('1', 'true', 'yes', 'on')
    app.run(debug=debug)
