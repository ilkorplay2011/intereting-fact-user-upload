document.addEventListener('DOMContentLoaded', () => {
    const BOOKMARKS_KEY = 'factoteka_bookmarks';

    // Auto-submit sort dropdown on /
    const sortSelect = document.getElementById('sort-select');
    if (sortSelect && sortSelect.form) {
        sortSelect.addEventListener('change', () => {
            sortSelect.form.submit();
        });
    }

    // Live character counter on /post
    const textarea = document.getElementById('fact-input');
    const counter = document.getElementById('char-counter');
    if (textarea && counter) {
        const maxLength = parseInt(counter.dataset.max, 10) || 500;
        const updateCounter = () => {
            const len = textarea.value.length;
            counter.textContent = `${len} / ${maxLength}`;
            counter.classList.toggle('is-warning', len >= Math.floor(maxLength * 0.84) && len < maxLength);
            counter.classList.toggle('is-limit', len >= maxLength);
        };
        textarea.addEventListener('input', updateCounter);
        updateCounter();
    }

    // Confirm delete forms on /admin
    document.querySelectorAll('.js-confirm-delete').forEach((form) => {
        form.addEventListener('submit', (event) => {
            const msg = form.dataset.confirm || 'Удалить запись?';
            if (!window.confirm(msg)) {
                event.preventDefault();
            }
        });
    });

    // Bookmarks helpers (localStorage)
    const loadBookmarks = () => {
        try {
            const raw = window.localStorage.getItem(BOOKMARKS_KEY);
            const parsed = raw ? JSON.parse(raw) : [];
            if (!Array.isArray(parsed)) return [];
            return [...new Set(parsed.map((id) => parseInt(id, 10)).filter((id) => Number.isInteger(id) && id > 0))];
        } catch {
            return [];
        }
    };

    const saveBookmarks = (ids) => {
        try {
            window.localStorage.setItem(BOOKMARKS_KEY, JSON.stringify(ids));
        } catch {
            // ignore quota/private mode errors
        }
    };

    const syncBookmarkUI = () => {
        const saved = new Set(loadBookmarks());
        document.querySelectorAll('.btn-bookmark').forEach((btn) => {
            const id = parseInt(btn.dataset.factId, 10);
            const isSaved = saved.has(id);
            btn.classList.toggle('is-saved', isSaved);
            btn.setAttribute('aria-pressed', isSaved ? 'true' : 'false');
            btn.title = isSaved ? 'Убрать из закладок' : 'Сохранить в закладки';
            const label = btn.querySelector('.bookmark-label');
            if (label) {
                label.textContent = isSaved ? 'Сохранено' : 'Сохранить';
            }
        });

        const countBadge = document.getElementById('bookmarks-count');
        if (countBadge) {
            countBadge.textContent = String(saved.size);
            countBadge.hidden = saved.size === 0;
        }
    };

    // Escape HTML for safe client rendering of bookmarked cards
    const escapeHtml = (str) =>
        String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');

    const isHttpUrl = (str) => /^https?:\/\//i.test(String(str || '').trim());

    const renderBookmarkedCard = (fact) => {
        let sourceHtml = '';
        if (fact.source) {
            const safeSource = escapeHtml(fact.source);
            const sourceContent = isHttpUrl(fact.source)
                ? `<a class="source-link" href="${safeSource}" target="_blank" rel="noopener noreferrer">${safeSource}</a>`
                : `<span class="source-text">${safeSource}</span>`;
            sourceHtml = `<div class="fact-source"><span>Источник:</span> ${sourceContent}</div>`;
        }

        const safeCategory = escapeHtml(fact.category);
        const safeText = escapeHtml(fact.text);
        const safeAuthor = escapeHtml(fact.author);
        const safeDate = escapeHtml(fact.formatted_date || '');

        return `
            <article class="fact-card">
                <a class="fact-text-link" href="${escapeHtml(fact.url)}">
                    <p class="fact-text">${safeText}</p>
                </a>
                ${sourceHtml}
                <div class="fact-card-meta-row">
                    <a class="badge" data-category="${safeCategory}" href="/?category=${encodeURIComponent(fact.category)}">${safeCategory}</a>
                    <div class="card-meta-actions">
                        <button
                            class="bookmark-btn btn-bookmark is-saved"
                            type="button"
                            data-fact-id="${fact.id}"
                            aria-pressed="true"
                            title="Убрать из закладок"
                            aria-label="Убрать факт из закладок"
                        >
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                                <path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>
                            </svg>
                        </button>
                        <button
                            class="like-btn btn-like ${fact.liked ? 'is-liked' : ''}"
                            type="button"
                            data-fact-id="${fact.id}"
                            data-like-url="${escapeHtml(fact.like_url)}"
                            aria-pressed="${fact.liked ? 'true' : 'false'}"
                            aria-label="Нравится"
                        >
                            <svg class="like-icon" width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                                <path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/>
                            </svg>
                            <span class="like-count">${fact.likes}</span>
                        </button>
                    </div>
                </div>
                <div class="fact-card-footer">
                    <span class="fact-author-date">${safeAuthor} &bull; ${safeDate}</span>
                    <button
                        class="copy-btn btn-copy"
                        type="button"
                        data-copy-text="${safeText}"
                        title="Скопировать текст"
                        aria-label="Скопировать текст факта"
                    >
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                            <rect width="14" height="14" x="8" y="8" rx="2" ry="2"/>
                            <path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>
                        </svg>
                        <span class="copy-label">Копировать</span>
                    </button>
                </div>
            </article>
        `;
    };

    const bookmarksToggle = document.getElementById('bookmarks-toggle');
    const mainFeed = document.getElementById('main-feed');
    const bookmarksView = document.getElementById('bookmarks-view');
    const bookmarksGrid = document.getElementById('bookmarks-grid');
    const bookmarksEmpty = document.getElementById('bookmarks-empty');
    const bookmarksBack = document.getElementById('bookmarks-back');

    let bookmarksMode = false;

    const renderBookmarksView = async () => {
        if (!bookmarksView || !bookmarksGrid || !bookmarksEmpty) return;
        const ids = loadBookmarks();
        if (ids.length === 0) {
            bookmarksGrid.innerHTML = '';
            bookmarksGrid.hidden = true;
            bookmarksEmpty.hidden = false;
            return;
        }
        try {
            const response = await fetch(`/api/facts?ids=${encodeURIComponent(ids.join(','))}&per_page=50`, {
                headers: { Accept: 'application/json' },
            });
            if (!response.ok) return;
            const data = await response.json();
            const items = data.items || [];
            if (items.length === 0) {
                bookmarksGrid.innerHTML = '';
                bookmarksGrid.hidden = true;
                bookmarksEmpty.hidden = false;
            } else {
                bookmarksGrid.innerHTML = items.map(renderBookmarkedCard).join('');
                bookmarksGrid.hidden = false;
                bookmarksEmpty.hidden = true;
                syncBookmarkUI();
            }
        } catch (err) {
            console.error('Ошибка загрузки сохранённых фактов:', err);
        }
    };

    const setBookmarksMode = (active) => {
        bookmarksMode = active;
        if (bookmarksToggle) {
            bookmarksToggle.classList.toggle('is-active', active);
            bookmarksToggle.setAttribute('aria-pressed', active ? 'true' : 'false');
        }
        if (mainFeed) mainFeed.hidden = active;
        if (bookmarksView) bookmarksView.hidden = !active;
        if (active) {
            renderBookmarksView();
        }
    };

    if (bookmarksToggle) {
        bookmarksToggle.addEventListener('click', () => {
            setBookmarksMode(!bookmarksMode);
        });
    }

    if (bookmarksBack) {
        bookmarksBack.addEventListener('click', () => {
            setBookmarksMode(false);
        });
    }

    // Copy helper
    const copyTextFallback = (text) => {
        const temp = document.createElement('textarea');
        temp.value = text;
        temp.style.position = 'fixed';
        temp.style.opacity = '0';
        document.body.appendChild(temp);
        temp.select();
        document.execCommand('copy');
        document.body.removeChild(temp);
    };

    // Delegated click handlers (work for both SSR cards and dynamic bookmark cards)
    document.addEventListener('click', async (event) => {
        const bookmarkBtn = event.target.closest('.btn-bookmark');
        if (bookmarkBtn) {
            const id = parseInt(bookmarkBtn.dataset.factId, 10);
            if (!id) return;
            const ids = loadBookmarks();
            const idx = ids.indexOf(id);
            if (idx >= 0) {
                ids.splice(idx, 1);
            } else {
                ids.unshift(id);
            }
            saveBookmarks(ids);
            syncBookmarkUI();
            if (bookmarksMode) {
                renderBookmarksView();
            }
            return;
        }

        const likeBtn = event.target.closest('.btn-like');
        if (likeBtn) {
            const url = likeBtn.dataset.likeUrl;
            const factId = likeBtn.dataset.factId;
            if (!url || likeBtn.disabled) return;
            likeBtn.disabled = true;
            try {
                const response = await fetch(url, {
                    method: 'POST',
                    headers: { Accept: 'application/json' },
                });
                if (!response.ok) return;
                const data = await response.json();
                document.querySelectorAll(`.btn-like[data-fact-id="${factId}"]`).forEach((el) => {
                    const countEl = el.querySelector('.like-count');
                    if (countEl) countEl.textContent = data.likes;
                    el.classList.toggle('is-liked', Boolean(data.liked));
                    el.setAttribute('aria-pressed', data.liked ? 'true' : 'false');
                });
            } catch (err) {
                console.error('Ошибка при обновлении лайка:', err);
            } finally {
                likeBtn.disabled = false;
            }
            return;
        }

        const copyBtn = event.target.closest('.btn-copy');
        if (copyBtn) {
            const text = copyBtn.dataset.copyText || '';
            const label = copyBtn.querySelector('.copy-label');
            const originalText = label ? label.textContent : '';
            try {
                if (navigator.clipboard && window.isSecureContext) {
                    await navigator.clipboard.writeText(text);
                } else {
                    copyTextFallback(text);
                }
                copyBtn.classList.add('is-copied');
                if (label) label.textContent = 'Скопировано!';
                setTimeout(() => {
                    copyBtn.classList.remove('is-copied');
                    if (label) label.textContent = originalText;
                }, 1800);
            } catch (err) {
                console.error('Не удалось скопировать текст:', err);
            }
        }
    });

    syncBookmarkUI();
});
