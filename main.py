from contextlib import closing
import os
import sqlite3

from flask import Flask, flash, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', os.urandom(32))

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'facts.db')
MAX_FACT_LENGTH = 500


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
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            '''
        )
        conn.commit()


init_db()


@app.route('/')
def main():
    with closing(get_connection()) as conn:
        rows = conn.execute('SELECT text FROM facts ORDER BY id DESC').fetchall()
    facts = [row['text'] for row in rows]
    return render_template('index.html', facts=facts)


@app.route('/post', methods=['GET', 'POST'])
def posts():
    if request.method == 'POST':
        fact = request.form.get('fact', '').strip()
        if not fact:
            flash('Факт не может быть пустым.', 'error')
            return redirect(url_for('posts'))
        if len(fact) > MAX_FACT_LENGTH:
            flash(f'Факт не должен превышать {MAX_FACT_LENGTH} символов.', 'error')
            return redirect(url_for('posts'))
        with closing(get_connection()) as conn:
            conn.execute('INSERT INTO facts (text) VALUES (?)', (fact,))
            conn.commit()
        flash('Факт добавлен', 'success')
        return redirect(url_for('main'))
    return render_template('post.html', max_length=MAX_FACT_LENGTH)


if __name__ == '__main__':
    debug = os.environ.get('FLASK_DEBUG', '').lower() in ('1', 'true', 'yes', 'on')
    app.run(debug=debug)
