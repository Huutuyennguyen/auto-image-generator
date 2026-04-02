// ============================================================
// Auto Image Generator - Frontend JavaScript
// ============================================================

let sheetRows = [];
let galleryImages = [];
let currentView = 'grid';

// ---- Helpers ----

function api(url, opts = {}) {
    if (opts.body && typeof opts.body === 'object') {
        opts.headers = { 'Content-Type': 'application/json', ...opts.headers };
        opts.body = JSON.stringify(opts.body);
    }
    return fetch(url, opts).then(r => r.json());
}

function $(id) { return document.getElementById(id); }

function escHtml(s) {
    const d = document.createElement('div');
    d.textContent = s;
    return d.innerHTML;
}

function formatBytes(b) {
    if (b < 1024) return b + ' B';
    if (b < 1048576) return (b / 1024).toFixed(1) + ' KB';
    return (b / 1048576).toFixed(1) + ' MB';
}

// ============================================================
// Dashboard - Sheet Data
// ============================================================

function loadSheetData() {
    const loading = $('sheetLoading');
    const error = $('sheetError');
    const empty = $('sheetEmpty');
    const table = $('sheetTable');

    if (loading) loading.classList.remove('d-none');
    if (error) error.classList.add('d-none');
    if (empty) empty.classList.add('d-none');
    if (table) table.classList.add('d-none');

    api('/api/sheet-data').then(data => {
        if (loading) loading.classList.add('d-none');

        if (!data.ok) {
            if (error) {
                error.textContent = data.error;
                error.classList.remove('d-none');
            }
            return;
        }

        sheetRows = data.rows;

        if (!sheetRows.length) {
            if (empty) empty.classList.remove('d-none');
            return;
        }

        renderSheetTable();
        if (table) table.classList.remove('d-none');
    }).catch(err => {
        if (loading) loading.classList.add('d-none');
        if (error) {
            error.textContent = 'Failed to connect. Check settings.';
            error.classList.remove('d-none');
        }
    });
}

function renderSheetTable() {
    const body = $('sheetBody');
    if (!body) return;

    body.innerHTML = sheetRows.map((row, i) => `
        <tr data-index="${i}" onclick="toggleRow(${i}, event)">
            <td><input type="checkbox" class="form-check-input row-check" data-index="${i}"
                       onchange="updateRowRange()"></td>
            <td class="text-muted">${i + 1}</td>
            <td><span class="badge bg-secondary">${escHtml(row.collection || '')}</span></td>
            <td title="${escHtml(row.prompt || '')}">${escHtml(row.prompt || '')}</td>
            <td class="text-muted" title="${escHtml(row.negative_prompt || '')}">${escHtml(row.negative_prompt || '')}</td>
            <td><span class="badge bg-info text-dark">${escHtml(row.style || '')}</span></td>
        </tr>
    `).join('');
}

function toggleRow(idx, event) {
    if (event.target.type === 'checkbox') return;
    const cb = document.querySelector(`.row-check[data-index="${idx}"]`);
    if (cb) {
        cb.checked = !cb.checked;
        updateRowRange();
    }
}

function toggleSelectAll() {
    const checked = $('selectAll').checked;
    document.querySelectorAll('.row-check').forEach(cb => cb.checked = checked);
    updateRowRange();
}

function updateRowRange() {
    const checks = document.querySelectorAll('.row-check:checked');
    const rows = document.querySelectorAll('#sheetBody tr');
    rows.forEach(tr => tr.classList.remove('row-selected'));

    if (checks.length === 0) {
        $('rowStart').value = '';
        $('rowEnd').value = '';
        return;
    }

    const indices = Array.from(checks).map(cb => parseInt(cb.dataset.index));
    checks.forEach(cb => {
        const tr = cb.closest('tr');
        if (tr) tr.classList.add('row-selected');
    });

    $('rowStart').value = Math.min(...indices) + 1;
    $('rowEnd').value = Math.max(...indices) + 1;
}

// ============================================================
// Dashboard - Generation
// ============================================================

function startGeneration() {
    const generator = $('generatorSelect').value;
    const rowStart = parseInt($('rowStart').value) || 0;
    const rowEnd = parseInt($('rowEnd').value) || 0;

    const btn = $('btnGenerate');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Starting...';

    api('/api/generate', {
        method: 'POST',
        body: {
            generator,
            row_start: rowStart ? rowStart - 1 : 0,
            row_end: rowEnd || 0,
        }
    }).then(data => {
        if (!data.ok) {
            alert('Error: ' + data.error);
            btn.disabled = false;
            btn.innerHTML = '<i class="bi bi-play-fill"></i> Start Generation';
            return;
        }
        listenProgress(data.job_id);
    }).catch(err => {
        alert('Connection error: ' + err);
        btn.disabled = false;
        btn.innerHTML = '<i class="bi bi-play-fill"></i> Start Generation';
    });
}

function listenProgress(jobId) {
    const card = $('progressCard');
    const preview = $('previewCard');
    const log = $('progressLog');
    const bar = $('progressBar');
    const label = $('progressLabel');
    const pct = $('progressPercent');

    card.classList.remove('d-none');
    log.innerHTML = '';

    const source = new EventSource('/api/progress/' + jobId);

    source.onmessage = function(e) {
        const msg = JSON.parse(e.data);

        switch (msg.type) {
            case 'start':
                addLog(log, `Starting generation: ${msg.total} rows, generators: ${msg.generators.join(', ')}`, 'info');
                break;

            case 'progress':
                const p = Math.round((msg.current / msg.total) * 100);
                bar.style.width = p + '%';
                pct.textContent = p + '%';
                label.textContent = `[${msg.current}/${msg.total}] ${msg.collection}`;
                addLog(log, `[${msg.current}/${msg.total}] ${msg.collection}: ${msg.prompt}`, 'progress');
                break;

            case 'image':
                addLog(log, `  Generated: ${msg.file} (${msg.generator})`, 'success');
                // Show preview
                preview.classList.remove('d-none');
                $('previewBody').innerHTML = `
                    <img src="/output/${msg.file}" class="img-fluid rounded mb-2 fade-in" style="max-height:250px">
                    <div class="small text-muted">${msg.collection} - ${msg.generator}</div>
                `;
                break;

            case 'error':
                addLog(log, `  Error (${msg.generator}): ${msg.message}`, 'error');
                break;

            case 'done':
                bar.style.width = '100%';
                bar.classList.remove('progress-bar-animated');
                pct.textContent = '100%';
                label.textContent = 'Done!';
                addLog(log, `Completed! Total images: ${msg.total_images}`, 'success');
                $('btnGenerate').disabled = false;
                $('btnGenerate').innerHTML = '<i class="bi bi-play-fill"></i> Start Generation';
                source.close();
                break;

            case 'heartbeat':
                break;
        }
    };

    source.onerror = function() {
        addLog(log, 'Connection lost.', 'error');
        source.close();
        $('btnGenerate').disabled = false;
        $('btnGenerate').innerHTML = '<i class="bi bi-play-fill"></i> Start Generation';
    };
}

function addLog(container, text, cls) {
    const line = document.createElement('div');
    line.className = 'log-' + cls;
    line.textContent = text;
    container.appendChild(line);
    container.scrollTop = container.scrollHeight;
}

// ============================================================
// Gallery
// ============================================================

function loadGallery() {
    const loading = $('galleryLoading');
    const empty = $('galleryEmpty');
    const grid = $('galleryGrid');

    if (loading) loading.classList.remove('d-none');
    if (empty) empty.classList.add('d-none');
    if (grid) grid.classList.add('d-none');

    api('/api/images').then(data => {
        if (loading) loading.classList.add('d-none');

        galleryImages = data.images || [];

        if (!galleryImages.length) {
            if (empty) empty.classList.remove('d-none');
            return;
        }

        // Populate collection filter
        const colFilter = $('filterCollection');
        if (colFilter) {
            const cols = [...new Set(galleryImages.map(img => img.collection))];
            colFilter.innerHTML = '<option value="">All Collections</option>' +
                cols.map(c => `<option value="${escHtml(c)}">${escHtml(c)}</option>`).join('');
        }

        applyFilters();
    }).catch(() => {
        if (loading) loading.classList.add('d-none');
        if (empty) empty.classList.remove('d-none');
    });
}

function applyFilters() {
    const gen = $('filterGenerator') ? $('filterGenerator').value : '';
    const col = $('filterCollection') ? $('filterCollection').value : '';
    const sort = $('filterSort') ? $('filterSort').value : 'newest';

    let filtered = [...galleryImages];

    if (gen) filtered = filtered.filter(img => img.generator === gen);
    if (col) filtered = filtered.filter(img => img.collection === col);

    if (sort === 'newest') filtered.sort((a, b) => b.mtime - a.mtime);
    else if (sort === 'oldest') filtered.sort((a, b) => a.mtime - b.mtime);
    else filtered.sort((a, b) => a.name.localeCompare(b.name));

    renderGallery(filtered);
}

function renderGallery(images) {
    const grid = $('galleryGrid');
    const count = $('imageCount');
    if (!grid) return;

    count.textContent = images.length + ' images';

    if (currentView === 'grid') {
        grid.innerHTML = images.map((img, i) => `
            <div class="col-6 col-md-4 col-lg-3 col-xl-2 fade-in" style="animation-delay:${i * 0.03}s">
                <div class="gallery-card" onclick="openImage('${escHtml(img.file)}', '${escHtml(img.name)}', '${escHtml(img.generator)} | ${escHtml(img.collection)} | ${formatBytes(img.size)}')">
                    <img src="/output/${img.file}" alt="${escHtml(img.name)}" loading="lazy">
                    <div class="card-info">
                        <div class="d-flex justify-content-between align-items-center">
                            <span class="badge badge-${img.generator}">${img.generator}</span>
                            <small class="text-muted">${escHtml(img.collection)}</small>
                        </div>
                    </div>
                </div>
            </div>
        `).join('');
    } else {
        grid.innerHTML = images.map(img => `
            <div class="col-12">
                <div class="d-flex align-items-center p-2 rounded gallery-card" style="cursor:pointer"
                     onclick="openImage('${escHtml(img.file)}', '${escHtml(img.name)}', '${escHtml(img.generator)} | ${escHtml(img.collection)} | ${formatBytes(img.size)}')">
                    <img src="/output/${img.file}" style="width:60px;height:60px;object-fit:cover;border-radius:8px" class="me-3">
                    <div class="flex-grow-1">
                        <div>${escHtml(img.name)}</div>
                        <small class="text-muted">${escHtml(img.collection)} &middot; ${formatBytes(img.size)}</small>
                    </div>
                    <span class="badge badge-${img.generator}">${img.generator}</span>
                </div>
            </div>
        `).join('');
    }

    grid.classList.remove('d-none');
}

function setView(view) {
    currentView = view;
    $('btnGrid').classList.toggle('active', view === 'grid');
    $('btnList').classList.toggle('active', view === 'list');
    applyFilters();
}

function openImage(file, name, meta) {
    $('modalImage').src = '/output/' + file;
    $('modalTitle').textContent = name;
    $('modalMeta').textContent = meta;
    $('modalDownload').href = '/output/' + file;
    new bootstrap.Modal($('imageModal')).show();
}

// ============================================================
// Settings
// ============================================================

function loadSettings() {
    const form = $('settingsForm');
    const loading = $('settingsLoading');

    if (loading) loading.classList.remove('d-none');
    if (form) form.classList.add('d-none');

    api('/api/settings').then(data => {
        if (loading) loading.classList.add('d-none');
        if (!data.ok) return;

        const s = data.settings;
        const fields = [
            'OPENAI_API_KEY', 'OPENART_API_KEY', 'GOOGLE_SHEET_ID',
            'GOOGLE_SHEET_NAME', 'GOOGLE_CREDENTIALS_PATH', 'IMAGE_SIZE',
            'IMAGES_PER_PROMPT', 'GENERATOR'
        ];
        fields.forEach(f => {
            const el = $(f);
            if (el) el.value = s[f] || '';
        });

        if (form) form.classList.remove('d-none');
    });
}

function saveSettings(event) {
    event.preventDefault();

    const fields = [
        'OPENAI_API_KEY', 'OPENART_API_KEY', 'GOOGLE_SHEET_ID',
        'GOOGLE_SHEET_NAME', 'GOOGLE_CREDENTIALS_PATH', 'IMAGE_SIZE',
        'IMAGES_PER_PROMPT', 'GENERATOR'
    ];

    const data = {};
    fields.forEach(f => {
        const el = $(f);
        if (el) data[f] = el.value;
    });

    api('/api/settings', { method: 'POST', body: data }).then(res => {
        const msg = $('settingsMsg');
        if (res.ok) {
            msg.className = 'alert alert-success mt-3';
            msg.textContent = 'Settings saved successfully!';
        } else {
            msg.className = 'alert alert-danger mt-3';
            msg.textContent = 'Error: ' + res.error;
        }
        msg.classList.remove('d-none');
        setTimeout(() => msg.classList.add('d-none'), 3000);
    });
}

function togglePassword(btn) {
    const input = btn.parentElement.querySelector('input');
    const icon = btn.querySelector('i');
    if (input.type === 'password') {
        input.type = 'text';
        icon.className = 'bi bi-eye-slash';
    } else {
        input.type = 'password';
        icon.className = 'bi bi-eye';
    }
}
