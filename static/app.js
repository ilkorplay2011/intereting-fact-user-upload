document.addEventListener('DOMContentLoaded', () => {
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

    // AJAX like buttons
    document.querySelectorAll('.btn-like').forEach((btn) => {
        btn.addEventListener('click', async () => {
            const url = btn.dataset.likeUrl;
            if (!url || btn.disabled) return;
            btn.disabled = true;
            try {
                const response = await fetch(url, {
                    method: 'POST',
                    headers: { 'Accept': 'application/json' },
                });
                if (!response.ok) return;
                const data = await response.json();
                const countEl = btn.querySelector('.like-count');
                if (countEl) countEl.textContent = data.likes;
                btn.classList.toggle('is-liked', Boolean(data.liked));
                btn.setAttribute('aria-pressed', data.liked ? 'true' : 'false');
            } catch (err) {
                console.error('Ошибка при обновлении лайка:', err);
            } finally {
                btn.disabled = false;
            }
        });
    });

    // Copy to clipboard buttons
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

    document.querySelectorAll('.btn-copy').forEach((btn) => {
        btn.addEventListener('click', async () => {
            const text = btn.dataset.copyText || '';
            const label = btn.querySelector('.copy-label');
            const originalText = label ? label.textContent : '';
            try {
                if (navigator.clipboard && window.isSecureContext) {
                    await navigator.clipboard.writeText(text);
                } else {
                    copyTextFallback(text);
                }
                btn.classList.add('is-copied');
                if (label) label.textContent = 'Скопировано!';
                setTimeout(() => {
                    btn.classList.remove('is-copied');
                    if (label) label.textContent = originalText;
                }, 1800);
            } catch (err) {
                console.error('Не удалось скопировать текст:', err);
            }
        });
    });
});
