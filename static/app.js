/* ============================================================
   AeroPhys — клиентский контроллер.
   Тонкий слой: fetch к API, отрисовка, анимации HUD.
============================================================ */
'use strict';

const API = '';
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const state = {
  profile: null,
  sessionId: null,
  task: null,
  screen: 'menu',
  telemetry: null,
  busy: false,
};

/* ---------- HUD ---------- */
function setEngineOnline(online) {
  const el = $('#hudEngine');
  const txt = $('#hudEngineText');
  const led = el.querySelector('.led');
  if (online) {
    led.classList.remove('offline');
    txt.textContent = 'ONLINE';
  } else {
    led.classList.add('offline');
    txt.textContent = 'OFFLINE';
  }
}

function updateHUD() {
  if (!state.profile) return;
  const score = String(state.profile.total_score).padStart(4, '0');
  $('#hudScore').textContent = score;
  $('#hudRank').textContent = state.profile.rank;
}

function showBack(show) {
  $('#backBtn').hidden = !show;
}

/* ---------- Навигация ---------- */
async function goMenu() {
  state.screen = 'menu';
  state.sessionId = null;
  state.task = null;
  showBack(false);
  await renderMenu();
}

async function goLevels() {
  state.screen = 'levels';
  state.sessionId = null;
  state.task = null;
  showBack(true);
  renderLevels();
}

/* ---------- API ---------- */
async function api(path, opts = {}) {
  try {
    const res = await fetch(API + path, {
      headers: { 'Content-Type': 'application/json' },
      ...opts,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    return await res.json();
  } catch (e) {
    setEngineOnline(false);
    throw e;
  }
}

async function loadState() {
  const p = await api('/api/state');
  state.profile = p;
  updateHUD();
  setEngineOnline(true);
}

async function startLevel(levelId) {
  if (state.busy) return;
  state.busy = true;
  try {
    const res = await api(`/api/level/${levelId}/start`, { method: 'POST' });
    state.sessionId = res.session_id;
    state.task = res.task;
    state.screen = 'level';
    showBack(true);
    renderStep();
  } catch (e) {
    alert('Не удалось начать уровень: ' + e.message);
  } finally {
    state.busy = false;
  }
}

async function submitAnswer(answer) {
  if (state.busy || !state.sessionId) return;
  state.busy = true;
  try {
    const res = await api(`/api/session/${state.sessionId}/answer`, {
      method: 'POST',
      body: JSON.stringify({ answer: String(answer) }),
    });
    if (res.correct) {
      if (res.completed) {
        state.profile = res.state;
        updateHUD();
        state.sessionId = null;
        state.task = null;
        renderMaster(res.level_id, res.first_time);
      } else {
        state.task = res.task;
        renderStep({ okMessage: 'Верно! Шаг принят.' });
      }
    } else {
      state.task = res.task;
      renderError(res.error_analysis);
    }
  } catch (e) {
    alert('Ошибка связи с ядром: ' + e.message);
  } finally {
    state.busy = false;
  }
}

/* ---------- Отрисовка ---------- */
function renderMenu() {
  const root = $('#screen');
  root.innerHTML = '';

  const screen = document.createElement('div');
  screen.className = 'screen';

  screen.innerHTML = `
    <div class="hero">
      <div>
        <h1>AeroPhys</h1>
        <p>GLASS COCKPIT · МЕХАНИКА И АЭРОДИНАМИКА</p>
      </div>
    </div>
    <div class="levels-head"><h2>РАЗДЕЛЫ</h2></div>
    <div id="sections"></div>
    <div class="levels-head"><h2>ЧЁРНЫЙ ЯЩИК</h2></div>
    <div id="telemetryPreview"></div>
    <button class="btn ghost w-full mt-16" id="resetBtn">СБРОСИТЬ ПРОГРЕСС И ТЕЛЕМЕТРИЮ</button>
  `;
  root.appendChild(screen);

  const sections = [
    { id: 1, title: 'Механика и Аэродинамика', grades: '8–11 кл.', active: true, emoji: '✈' },
    { id: 2, title: 'Молекулярная физика и Двигатели', grades: '8–11 кл.', active: false, emoji: '⚙' },
    { id: 3, title: 'Электродинамика и Авионика', grades: '8–11 кл.', active: false, emoji: '⚡' },
    { id: 4, title: 'Колебания, Волны и Оптика', grades: '8–11 кл.', active: false, emoji: '📡' },
    { id: 5, title: 'Квантовая и Ядерная физика', grades: '8–11 кл.', active: false, emoji: '⚛' },
  ];

  const list = $('#sections', screen);
  sections.forEach(sec => {
    const card = document.createElement('div');
    card.className = 'section-card' + (sec.active ? '' : ' locked');
    card.innerHTML = `
      <div class="icon">${sec.emoji}</div>
      <div class="meta">
        <div class="title">${sec.title}</div>
        <div class="sub">${sec.grades} · 20 уровней</div>
      </div>
      <div class="chip${sec.active ? '' : ' lock'}">${sec.active ? 'ACTIVE' : 'LOCKED'}</div>
    `;
    card.addEventListener('click', () => {
      if (sec.active) goLevels();
      else alert('Раздел в разработке.');
    });
    list.appendChild(card);
  });

  const resetBtn = $('#resetBtn', screen);
  resetBtn.addEventListener('click', async () => {
    if (!confirm('Сбросить весь прогресс и телеметрию? Это действие необратимо.')) return;
    resetBtn.disabled = true;
    resetBtn.textContent = 'СБРОС…';
    try {
      const res = await api('/api/reset', { method: 'POST' });
      state.profile = res.state;
      updateHUD();
      await renderMenu();
    } catch (e) {
      alert('Не удалось сбросить: ' + e.message);
      resetBtn.disabled = false;
      resetBtn.textContent = 'СБРОСИТЬ ПРОГРЕСС И ТЕЛЕМЕТРИЮ';
    }
  });

  loadTelemetryPreview();
}

async function loadTelemetryPreview() {
  try {
    const t = await api('/api/telemetry');
    state.telemetry = t;
    const box = $('#telemetryPreview');
    if (!box) return;
    box.innerHTML = renderTelemetryHTML(t, true);
  } catch (e) {
    // тихо
  }
}

function renderTelemetryHTML(t, compact) {
  const total = t.total || 0;
  const byType = t.by_type || {};
  const units = byType.units || 0;
  const formula = byType.formula || 0;
  const calc = byType.calc || 0;
  const other = byType.other || 0;

  const max = Math.max(units, formula, calc, other, 1);
  const pct = v => Math.round((v / max) * 100);

  const parts = [];
  parts.push(`<div class="telemetry-grid">`);
  parts.push(`
    <div class="telemetry-box">
      <div class="label">Всего ошибок</div>
      <div class="value">${total}</div>
    </div>
  `);
  parts.push(`
    <div class="telemetry-box ${units >= 3 ? 'warn' : ''}">
      <div class="label">Единицы СИ</div>
      <div class="value">${units}</div>
      <div class="telemetry-bar ${units >= 3 ? 'warn' : ''}"><i style="width:${pct(units)}%"></i></div>
    </div>
  `);
  parts.push(`
    <div class="telemetry-box ${formula >= 3 ? 'danger' : ''}">
      <div class="label">Формулы</div>
      <div class="value">${formula}</div>
      <div class="telemetry-bar ${formula >= 3 ? 'danger' : ''}"><i style="width:${pct(formula)}%"></i></div>
    </div>
  `);
  parts.push(`
    <div class="telemetry-box ${calc >= 3 ? 'warn' : ''}">
      <div class="label">Вычисления</div>
      <div class="value">${calc}</div>
      <div class="telemetry-bar ${calc >= 3 ? 'warn' : ''}"><i style="width:${pct(calc)}%"></i></div>
    </div>
  `);
  parts.push(`</div>`);

  if (!compact && t.by_level && t.by_level.length) {
    parts.push(`<div class="card"><div class="card-title">ТОП ПРОБЛЕМНЫХ ТЕМ</div>`);
    t.by_level.forEach(row => {
      parts.push(`
        <div class="telemetry-row">
          <span class="name">#${row.level_id} ${row.name}</span>
          <span class="cnt">${row.count}</span>
        </div>
      `);
    });
    parts.push(`</div>`);
  }

  if (!compact && t.recent && t.recent.length) {
    parts.push(`<div class="card"><div class="card-title">ПОСЛЕДНИЕ ИНЦИДЕНТЫ</div>`);
    t.recent.slice(0, 8).forEach(r => {
      parts.push(`
        <div class="telemetry-row">
          <span class="name">L${r.level_id} · шаг ${r.step} · ${r.error_type}</span>
          <span class="cnt">${r.your_answer} → ${r.correct_answer}</span>
        </div>
      `);
    });
    parts.push(`</div>`);
  }

  if (total === 0) {
    parts.push(`<div class="empty-note">Ошибок пока нет — идеальный полёт.</div>`);
  }

  return parts.join('');
}

function renderLevels() {
  const root = $('#screen');
  root.innerHTML = '';

  const screen = document.createElement('div');
  screen.className = 'screen';

  const profile = state.profile;
  const completed = Object.values(profile.completed_levels || {}).filter(Boolean).length;

  screen.innerHTML = `
    <div class="hero">
      <div>
        <h1>Механика и Аэродинамика</h1>
        <p>РАЗДЕЛ 1 · 20 УРОВНЕЙ</p>
      </div>
    </div>
    <div class="levels-head">
      <h2>УРОВНИ</h2>
      <div class="progress-pill">${completed} / 20</div>
    </div>
    <div class="levels-grid" id="levelsGrid"></div>
  `;
  root.appendChild(screen);

  const grid = $('#levelsGrid', screen);
  profile.levels.forEach(lvl => {
    const unlocked = profile.unlocked_levels.includes(lvl.id);
    const mastered = profile.completed_levels[String(lvl.id)] === true;
    const btn = document.createElement('div');
    btn.className = 'lvl ' + (unlocked ? 'unlocked' : 'locked');
    btn.innerHTML = `
      ${mastered ? '<div class="star">★</div>' : ''}
      <div class="num">${String(lvl.id).padStart(2, '0')}</div>
      <div class="name">${lvl.name}</div>
    `;
    if (unlocked) btn.addEventListener('click', () => startLevel(lvl.id));
    grid.appendChild(btn);
  });
}

function renderStep(opts = {}) {
  const root = $('#screen');
  root.innerHTML = '';

  const task = state.task;
  if (!task) return;

  const step = task.step;
  const pct = ((step - 1) / 10) * 100;
  const zone = step <= 3 ? 'БАЗА' : step <= 6 ? 'РАСЧЁТ' : step <= 8 ? 'ЕДИНИЦЫ СИ' : 'ОБРАТНЫЕ';

  const marks = Array.from({ length: 10 }, (_, i) => {
    const idx = i + 1;
    let cls = 'glide-mark';
    if (idx < step) cls += ' done';
    else if (idx === step) cls += ' current';
    return `<span class="${cls}"></span>`;
  }).join('');

  const screen = document.createElement('div');
  screen.className = 'screen';

  let answerHTML = '';
  if (task.is_choice) {
    answerHTML = `
      <div class="answer-grid" id="choiceGrid">
        ${task.options.map(o => `<button class="opt-btn" data-val="${o}">${o}</button>`).join('')}
      </div>
    `;
  } else {
    answerHTML = `
      <div class="input-row">
        <input type="text" id="answerInput" placeholder="Введи число…" inputmode="decimal" autocomplete="off">
        <button class="submit-btn" id="submitBtn">✓</button>
      </div>
    `;
  }

  screen.innerHTML = `
    <div class="hero">
      <div>
        <h1>Уровень ${String(task.level_id).padStart(2, '0')}: ${task.level_name}</h1>
        <p>ШАГ ${String(step).padStart(2, '0')} / 10 · ${zone}</p>
      </div>
    </div>

    <div class="glide">
      <div class="glide-top">
        <span class="step">STEP ${String(step).padStart(2, '0')}</span>
        <span class="zone">${zone}</span>
      </div>
      <div class="glide-track">
        <div class="glide-scale"></div>
        <div class="glide-marks">${marks}</div>
        <div class="glide-plane" style="left:${pct}%">✈</div>
      </div>
      <div class="glide-zones">
        <span>01–03 БАЗА</span>
        <span>04–06 РАСЧЁТ</span>
        <span>07–08 ЕДИНИЦЫ</span>
        <span>09–10 ОБРАТНЫЕ</span>
      </div>
    </div>

    <div class="card">
      <div class="task-text">${task.question}</div>
      ${answerHTML}
      <div id="feedback">${opts.okMessage ? `<div class="feedback ok">${opts.okMessage}</div>` : ''}</div>
    </div>
  `;
  root.appendChild(screen);

  if (task.is_choice) {
    $$('.opt-btn', screen).forEach(btn => {
      btn.addEventListener('click', () => {
        if (state.busy) return;
        // Блокируем все кнопки сразу
        $$('.opt-btn', screen).forEach(b => { b.disabled = true; });
        submitAnswer(btn.dataset.val);
      });
    });
  } else {
    const input = $('#answerInput', screen);
    const submit = () => {
      const v = input.value.trim();
      if (!v) return;
      input.disabled = true;
      $('#submitBtn', screen).disabled = true;
      submitAnswer(v);
    };
    $('#submitBtn', screen).addEventListener('click', submit);
    input.addEventListener('keypress', e => {
      if (e.key === 'Enter') submit();
    });
    input.focus();
  }
}

/* ---------- Ошибка: разбор + кнопка ручного перезапуска ---------- */
function renderError(analysis) {
  const root = $('#screen');
  const fb = $('#feedback', root);
  const card = $('.card', root);
  if (!fb || !card) return;

  // Блокируем все элементы ввода
  $$('.opt-btn, #submitBtn, #answerInput', root).forEach(el => {
    el.disabled = true;
  });

  // Подсвечиваем неверно нажатую кнопку
  if (analysis.your_answer !== undefined) {
    $$('.opt-btn', root).forEach(b => {
      if (b.dataset.val === String(analysis.your_answer) && !b.classList.contains('wrong')) {
        b.classList.add('wrong');
      }
    });
  }

  fb.innerHTML = `
    <div class="feedback err">
      <b>ОШИБКА НА ШАГЕ.</b> Раунд сброшен на Шаг 01 с новыми числами.
      <div class="steps">
        <div><b>1) Дано:</b> ${analysis.question}</div>
        <div><b>2) Формула:</b> ${analysis.formula}</div>
        <div><b>3) Решение:</b> ${analysis.explanation}</div>
        <div><b>4) Правильный ответ:</b> <b>${analysis.correct_answer}</b></div>
        <div><b>5) Ловушка:</b> ${analysis.trap}</div>
        <div><b>Ваш ответ:</b> ${analysis.your_answer}</div>
      </div>
      <button class="btn amber w-full mt-12" id="restartRoundBtn">ПОНЯЛ, НАЧАТЬ ЗАНОВО С ШАГА 01</button>
    </div>
  `;
  card.classList.add('shake');
  setTimeout(() => card.classList.remove('shake'), 500);

  // Ручной переход к новой задаче (шаг 1) — только по клику
  const btn = $('#restartRoundBtn', fb);
  if (btn) {
    btn.addEventListener('click', () => {
      if (state.task) renderStep();
    });
  }
}

function renderMaster(levelId, firstTime) {
  const root = $('#screen');
  root.innerHTML = '';

  const screen = document.createElement('div');
  screen.className = 'screen';
  screen.innerHTML = `
    <div class="master-card">
      <div class="emoji">★</div>
      <h2>Уровень ${String(levelId).padStart(2, '0')} пройден на 10/10</h2>
      <p>${firstTime ? '+55 баллов. Следующий уровень открыт.' : 'Повторное прохождение — без новых баллов.'}</p>
      <button class="btn primary w-full mt-16" id="toLevels">← К уровням</button>
    </div>
  `;
  root.appendChild(screen);
  $('#toLevels', screen).addEventListener('click', () => goLevels());
}

/* ---------- Кнопка «Назад» ---------- */
$('#backBtn').addEventListener('click', () => {
  if (state.screen === 'menu') return;
  if (state.screen === 'levels') goMenu();
  else if (state.screen === 'level') goLevels();
});

/* ---------- Запуск ---------- */
async function boot() {
  setEngineOnline(false);
  try {
    await loadState();
    await goMenu();
  } catch (e) {
    $('#screen').innerHTML = `
      <div class="card">
        <div class="card-title">ОШИБКА СОЕДИНЕНИЯ</div>
        <p class="muted">Не удалось связаться с Python-ядром. Убедитесь, что сервер запущен на <span class="mono">http://127.0.0.1:8000</span>.</p>
      </div>
    `;
  }
}

boot();
