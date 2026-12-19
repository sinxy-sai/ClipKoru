'use strict';

const $ = (id) => document.getElementById(id);
const token = document.querySelector('[name=session]').content;
const labels = { video: '视频', image: '图片', cover: '封面', audio: '音频' };
const pages = { new: '新建下载', queue: '下载队列', history: '下载记录' };
const esc = (value) =>
  String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
const active = (job) => ['waiting', 'running', 'stopping'].includes(job.status);
const osTheme = matchMedia('(prefers-color-scheme: dark)');
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
const selected = new Set(['video']);
let current = 'new',
  filter = 'all',
  results = [],
  parsing = false,
  adding = false;
let state = { jobs: [], history: [], settings: {}, theme: document.documentElement.dataset.theme };
let proposedTheme = null,
  lastState = '',
  requestNo = 0,
  quitting = false,
  toastTimer,
  online = null;

async function api(endpoint, data = {}) {
  let response;
  try {
    response = await fetch('/api/' + endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-ClipKoru': token },
      body: JSON.stringify(data),
    });
  } catch {
    throw Error('无法连接本地服务，请重新启动 ClipKoru。');
  }
  const value = await response.json();
  if (!response.ok) throw Error(value.error || '操作未完成，请重试。');
  return value;
}
function toast(message, error = false) {
  clearTimeout(toastTimer);
  const box = $('toast');
  const host = document.querySelector('dialog[open]') || document.body;
  host.append(box);
  box.innerHTML = icon(error ? 'error' : 'done') + '<span>' + esc(message) + '</span>';
  box.classList.toggle('error', error);
  box.hidden = false;
  toastTimer = setTimeout(() => (box.hidden = true), 3300);
}
function confirmAction(title, text, yes) {
  $('confirmTitle').textContent = title;
  $('confirmText').textContent = text;
  $('confirm').querySelector('[data-action=yes]').textContent = yes;
  $('confirm').returnValue = 'no';
  $('confirm').showModal();
  return new Promise((resolve) =>
    $('confirm').addEventListener('close', () => resolve($('confirm').returnValue === 'yes'), {
      once: true,
    }),
  );
}
function useTheme(value) {
  const dark = value === 'dark' || (value === 'system' && osTheme.matches);
  const theme = dark ? 'dark' : 'light';
  document.documentElement.dataset.theme = theme;
  $('favicon').href = `/brand/ClipKoru-${dark ? 'Dark' : 'Light'}-small.svg`;
  document.querySelector('[name=theme-color]').content = dark ? '#111821' : '#f5f8f7';
  const button = $('themeSwitch');
  button.title = dark ? '切换浅色外观' : '切换深色外观';
  button.setAttribute('aria-label', button.title);
  button.innerHTML = icon(dark ? 'sun' : 'moon');
  document
    .querySelectorAll('[data-theme-choice]')
    .forEach((b) => b.setAttribute('aria-pressed', b.dataset.themeChoice === value));
  lineField.theme(dark);
}
osTheme.addEventListener('change', () => useTheme(proposedTheme ?? state.theme));
$('settings').addEventListener('close', () => {
  proposedTheme = null;
  useTheme(state.theme);
});
function setStatus(value) {
  if (online === value) return;
  online = value;
  $('status').className = value ? 'ready' : 'offline';
  $('statusLabel').textContent = value ? '本地服务正常' : '服务离线';
}
function formatSize(bytes) {
  const unit = bytes > 0 ? Math.min(3, Math.floor(Math.log(bytes) / Math.log(1024))) : 0;
  return (bytes / Math.pow(1024, unit)).toFixed(unit ? 1 : 0) + ' ' + ['B', 'KB', 'MB', 'GB'][unit];
}
const duration = (n) =>
  [Math.floor(n / 3600), Math.floor(n / 60) % 60, n % 60]
    .slice(n >= 3600 ? 0 : 1)
    .map((n) => String(n).padStart(2, '0'))
    .join(':');
function changePage(target) {
  current = target;
  for (const key of Object.keys(pages)) $(key).hidden = key !== target;
  document.querySelectorAll('nav button').forEach((b) => {
    if (b.dataset.page === target) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
  });
  $('pageTitle').textContent = pages[target];
  $('platforms').hidden = target !== 'new';
  $('pageInfo').hidden = target === 'new';
  document.body.dataset.page = target;
  document.title = target === 'new' ? 'ClipKoru' : pages[target] + ' · ClipKoru';
  renderActivity();
  window.scrollTo(0, 0);
}
function chooseButtons(kinds, chosen, ref = '') {
  return kinds
    .map(
      (
        k,
      ) => `<button class="chip" data-kind="${k}" data-ref="${esc(ref)}" aria-pressed="${chosen.has(k)}">
    ${icon(k)}${labels[k]}${icon('check')}</button>`,
    )
    .join('');
}
function action(name, id, svg, text, style = 'icon') {
  return `<button data-action="${name}" data-id="${esc(id)}" class="${style}" title="${text}" aria-label="${text}">${icon(svg)}${style === 'icon' ? '' : text}</button>`;
}
function timeString(seconds, short = false) {
  const date = new Date(seconds * 1000);
  const fmt = { hour: '2-digit', minute: '2-digit', hour12: false };
  if (!short) Object.assign(fmt, { month: 'numeric', day: 'numeric' });
  return date.toLocaleString('zh-CN', fmt);
}
function empty(title, sub, link = false, kind = 'download') {
  return `<div class="empty">
    <div class="empty-mark" aria-hidden="true"><i></i><span>${icon(kind)}</span><i></i></div>
    <h3>${title}</h3><p>${sub}</p>
    ${link ? '<button data-page="new" class="tonal">' + icon('add') + '新建下载</button>' : ''}
    </div>`;
}
function thumb(item) {
  const image = item.preview
    ? `<img loading="lazy" alt="" src="/preview/${encodeURIComponent(item.ref)}">`
    : '';
  const time = item.duration ? `<small>${duration(item.duration)}</small>` : '';
  return `<div class="thumb">${icon(item.videos ? 'video' : 'image')}${image}${time}</div>`;
}
document.addEventListener(
  'error',
  (e) => {
    if (e.target.matches?.('.thumb img')) e.target.hidden = true;
  },
  true,
);
function heading(item, more) {
  const info = [item.author, ...more]
    .filter(Boolean)
    .map((s) => `<span>${esc(s)}</span>`)
    .join('');
  return `<h3 title="${esc(item.title)}">${esc(item.title)}</h3>
    <div class="meta"><span class="site">${siteIcon(item.site)}${esc(item.site)}</span>${info}</div>`;
}
function resultRow(item) {
  const info = [
    item.videos > 1 ? item.videos + ' 个视频' : '',
    item.width && item.height ? item.width + ' × ' + item.height : '',
    item.images ? item.images + ' 张图片' : '',
  ];
  return `<article class="row parsed-row">${thumb(item)}
     <div class="detail">${heading(item, info)}<div class="choices">${chooseButtons(item.kinds, item.selected, item.ref)}</div></div>
     <div class="actions">${action('add', item.ref, 'download', '下载', 'tonal')}${action('discard', item.ref, 'close', '移除')}</div></article>`;
}
function updateChosen() {
  const n = results.filter((i) => i.selected.size).length;
  const feedback = $('feedback');
  if (n === results.length) {
    feedback.querySelector('#selectionWarning')?.remove();
    if (!feedback.textContent) feedback.hidden = true;
  } else if (!feedback.querySelector('#selectionWarning')) {
    const warning = message('有作品尚未选择下载内容，批量下载时会跳过。', true);
    feedback.insertAdjacentHTML('beforeend', warning);
    feedback.lastElementChild.id = 'selectionWarning';
    feedback.hidden = false;
  }
  const all = $('addAll');
  if (!all) return;
  all.disabled = !n || adding;
  all.innerHTML = icon('download') + '下载所选' + (n ? ' (' + n + ')' : '');
  for (const b of $('parsed').querySelectorAll('[data-action=add]')) {
    b.disabled = adding || !results.find((i) => i.ref === b.dataset.id)?.selected.size;
  }
}
function renderResults() {
  $('recent').hidden = Boolean(results.length || parsing);
  $('parsed').hidden = !results.length;
  $('parsed').innerHTML = results.length
    ? `<div class="section-head"><h2>解析结果<span class="amount">${results.length}</span></h2>
    <button class="primary" id="addAll" data-action="addAll">下载所选</button></div>
    <div class="list">${results.map(resultRow).join('')}</div>`
    : '';
  updateChosen();
}
function jobRow(job) {
  const live = active(job);
  const choices = job.selected.map((k) => labels[k]).join(' / ');
  const percent = Math.min(100, Math.max(0, Math.floor(job.progress)));
  const speed = job.speed ? formatSize(job.speed) + '/s' : '';
  const buttons = live
    ? action('cancel', job.id, 'stop', '取消任务')
    : action('retry', job.id, 'refresh', '重试', 'tonal') + action('remove', job.id, 'close', '移除任务');
  const progress = live
    ? `<div class="progress" role="progressbar" aria-label="下载进度" aria-valuenow="${percent}"><span style="width:${percent}%"></span></div>`
    : '';
  return `<article class="row job">${thumb(job)}<div class="detail">${heading(job, [choices])}
    ${progress}<div class="task-info ${esc(job.status)}"><span>${esc(job.label)}</span>
    ${live ? `<span>${speed}　${percent}%</span>` : ''}</div></div>
    <div class="actions">${buttons}</div></article>`;
}
function historyRow(item, full = false) {
  const choices = item.selected.map((k) => labels[k]).join(' / ');
  const info = [choices, formatSize(item.size)];
  const buttons =
    action('open', item.id, 'folder', '打开文件夹') +
    (full ? action('forget', item.id, 'trash', '移除记录') : '');
  return `<article class="row history-row" title="${esc(item.folder)}">${thumb(item)}
    <div class="detail">${heading(item, info)}</div>
    <time>${timeString(item.timestamp, full)}</time>
    <div class="actions">${buttons}</div></article>`;
}
function renderHistory() {
  const q = $('search').value.trim().toLowerCase();
  const matches = state.history.filter((i) =>
    [i.title, i.author, i.site, i.key].join(' ').toLowerCase().includes(q),
  );
  $('erase').disabled = !state.history.length;
  const groups = new Map();
  for (const item of matches) {
    const day = new Date(item.timestamp * 1000).toLocaleDateString('zh-CN', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    });
    if (!groups.has(day)) groups.set(day, []);
    groups.get(day).push(item);
  }
  $('records').innerHTML =
    Array.from(
      groups,
      ([day, items]) =>
        `<h2 class="day">${day}</h2><div class="list">${items.map((i) => historyRow(i, true)).join('')}</div>`,
    ).join('') ||
    (q
      ? empty('没有匹配的记录', '请换个关键词试试', false, 'search')
      : empty('还没有下载记录', '保存完成后，你可以在这里打开文件夹', true, 'history'));
}
function renderActivity() {
  const { jobs, history } = state;
  const running = jobs.filter(active).length;
  $('number').hidden = !jobs.length;
  $('number').textContent = jobs.length;
  if (current === 'new') {
    $('recents').innerHTML =
      jobs.slice(0, 2).map(jobRow).join('') +
        history
          .slice(0, 3)
          .map((i) => historyRow(i))
          .join('') || empty('暂无下载记录', '完成的下载会显示在这里');
  } else if (current === 'queue') {
    $('pageInfo').textContent = `${running} 个任务进行中 · 最多同时下载 3 个作品`;
    const visible = jobs.filter((i) => filter === 'all' || (filter === 'working') === active(i));
    $('jobs').innerHTML =
      visible.map(jobRow).join('') ||
      (filter === 'all'
        ? empty('队列中没有任务', '解析链接后，在结果中选择需要的内容', true, 'queue')
        : empty(
            filter === 'other' ? '没有失败或取消的任务' : '没有进行中的任务',
            '你可以切换到全部任务查看其他状态',
            false,
            'done',
          ));
    $('finished').innerHTML = history.length
      ? `<div class="section-head"><h2>最近完成</h2><button class="text" data-page="history">查看全部${icon('chevron')}</button></div>
       <div class="list">${history
         .slice(0, 4)
         .map((i) => historyRow(i))
         .join('')}</div>`
      : '';
  } else {
    $('pageInfo').textContent = `已保存 ${history.length} 条记录 · 仅保留最近 200 条`;
    renderHistory();
  }
}
function syncSettings() {
  const s = state.settings;
  $('location').textContent = s.directory;
  $('location').parentElement.title = '打开 ' + s.directory;
  $('quickQuality').value = s.quality;
  $('quickAudio').value = s.audio;
  $('selectedQuality').textContent = $('quickQuality').selectedOptions[0]?.textContent || '最高画质';
  $('selectedAudio').textContent = s.audio.toUpperCase();
}
async function refresh() {
  const seq = ++requestNo;
  try {
    const data = await api('state');
    if (seq !== requestNo || quitting) return;
    setStatus(true);
    const serialized = JSON.stringify(data);
    if (serialized === lastState) return;
    const finished = data.history[0];
    if (finished && state.jobs.some((j) => j.id === finished.id))
      toast('下载完成，已保存 ' + finished.files.length + ' 个文件');
    const changeTheme = !lastState || state.theme !== data.theme;
    lastState = serialized;
    state = data;
    $('mode').textContent = data.web ? '本地 Web 版' : 'Windows 桌面版';
    $('version').textContent = 'v' + data.version;
    $('quit').hidden = !data.web;
    if (changeTheme && proposedTheme === null) useTheme(state.theme);
    syncSettings();
    renderActivity();
  } catch (e) {
    if (seq !== requestNo) return;
    if (online !== false) toast(e.message, true);
    setStatus(false);
  }
}

function onInput() {
  const text = $('input').value;
  const count = (text.match(/https?\\?:\/\//gi) || []).length;
  $('count').innerHTML = `<b>${count}</b> / 20<span> 条链接</span>`;
  $('count').classList.toggle('over', count > 20);
  $('clearInput').hidden = !text;
  if (!parsing) {
    if (results.length) {
      results = [];
      renderResults();
    }
    $('feedback').hidden = true;
  }
}
function appendText(value) {
  const text = [$('input').value.trim(), value].filter(Boolean).join('\n');
  if (text.length > 32000) return toast('超过 32,000 个字符，请分批导入', true);
  $('input').value = text;
  onInput();
  $('input').focus();
  $('input').scrollTop = $('input').scrollHeight;
}
async function importText(file) {
  if (!file) return;
  if (!file.name.toLowerCase().endsWith('.txt') || file.size > 128000)
    return toast('请选择小于 128 KB 的 TXT 文件', true);
  try {
    appendText(new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()));
  } catch {
    toast('请用 UTF-8 编码保存文件后再试', true);
  }
}
function message(text, error = false) {
  return `<p class="${error ? 'problem' : 'notice'}">${icon(error ? 'error' : 'done')}<span>${esc(text)}</span></p>`;
}
async function inspect() {
  const text = $('input').value.trim();
  if (parsing || adding) return;
  if (!text) {
    $('input').focus();
    return toast('请先粘贴作品链接或分享文案');
  }
  parsing = true;
  lineField.processing(true);
  $('inspect').disabled = true;
  $('inspect').innerHTML = icon('loader') + '解析中';
  $('feedback').hidden = false;
  $('feedback').innerHTML = '<div class="waiting">' + icon('loader') + '正在读取作品信息…</div>';
  results = [];
  renderResults();
  try {
    const data = await api('inspect', { text });
    if (text !== $('input').value.trim()) return;
    results = data.results.map((p) => {
      const defaults = p.kinds.filter((k) => selected.has(k));
      if (!p.videos && p.images && selected.has('video') && !defaults.includes('image'))
        defaults.unshift('image');
      return { ...p, selected: new Set(defaults) };
    });
    $('feedback').innerHTML =
      (data.duplicates ? message('已合并 ' + data.duplicates + ' 条重复作品。') : '') +
      data.errors.map((e) => message(e.source + '　' + e.message, true)).join('');
  } catch (e) {
    $('feedback').innerHTML = message(e.message, true);
  } finally {
    parsing = false;
    lineField.processing(false);
    $('feedback').hidden = !$('feedback').textContent || text !== $('input').value.trim();
    $('inspect').disabled = false;
    $('inspect').innerHTML = '解析链接' + icon('arrow');
    renderResults();
    if (results.length && current === 'new')
      $('parsed').scrollIntoView({
        block: 'nearest',
        behavior: reduceMotion.matches ? 'instant' : 'smooth',
      });
  }
}
async function enqueue(id) {
  if (adding) return;
  const chosen = results.filter((i) => (!id || i.ref === id) && i.selected.size);
  if (!chosen.length) return toast('请先选择下载内容');
  adding = true;
  updateChosen();
  try {
    const items = chosen.map((i) => ({ ref: i.ref, kinds: [...i.selected] }));
    await api('add', { items });
    results = results.filter((i) => !chosen.includes(i));
    renderResults();
    await refresh();
    toast('已添加 ' + items.length + ' 个下载任务');
    if (!results.length) {
      filter = 'all';
      $('filter')
        .querySelectorAll('button')
        .forEach((b) => b.setAttribute('aria-pressed', b.dataset.filter === filter));
      if (!$('feedback').querySelector('.problem')) {
        $('input').value = '';
        onInput();
      }
      changePage('queue');
    }
  } finally {
    adding = false;
    updateChosen();
  }
}
function toggleKind(button) {
  const { ref, kind } = button.dataset;
  const list = ref ? results.find((p) => p.ref === ref)?.selected : selected;
  if (!list) return;
  if (list.has(kind)) {
    if (!ref && list.size === 1) return toast('至少保留一种默认下载内容');
    list.delete(kind);
  } else list.add(kind);
  button.setAttribute('aria-pressed', list.has(kind));
  if (!ref && results.length) {
    results.forEach((i) => {
      if (i.kinds.includes(kind)) selected.has(kind) ? i.selected.add(kind) : i.selected.delete(kind);
    });
    renderResults();
  }
  updateChosen();
}
async function saveConfig(data) {
  const result = await api('config', data);
  state.settings = result;
  syncSettings();
  await refresh();
}
async function saveTheme(theme) {
  await api('theme', { theme });
  state.theme = theme;
  useTheme(theme);
  await refresh();
}
async function act(button) {
  const { page, action, id, kind, filter: nextFilter, themeChoice } = button.dataset;
  if (page) return changePage(page);
  if (kind) return toggleKind(button);
  if (nextFilter) {
    filter = nextFilter;
    $('filter')
      .querySelectorAll('button')
      .forEach((b) => b.setAttribute('aria-pressed', b === button));
    return renderActivity();
  }
  if (themeChoice) {
    proposedTheme = themeChoice;
    return useTheme(themeChoice);
  }
  switch (action) {
    case 'theme':
      await saveTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
      break;
    case 'paste':
      try {
        const value = await navigator.clipboard.readText();
        if (!value.trim()) return toast('剪贴板中没有文字');
        appendText(value);
      } catch {
        $('input').focus();
        toast('请按 Ctrl + V 将链接粘贴到输入框');
      }
      break;
    case 'import':
      $('file').click();
      break;
    case 'clearInput':
      $('input').value = '';
      onInput();
      $('input').focus();
      break;
    case 'inspect':
      await inspect();
      break;
    case 'discard':
      results = results.filter((i) => i.ref !== id);
      renderResults();
      break;
    case 'add':
    case 'addAll':
      await enqueue(id);
      break;
    case 'open':
      await api('open', { id });
      break;
    case 'cancel':
    case 'retry':
    case 'remove':
    case 'forget':
      await api('control', { action, id });
      await refresh();
      break;
    case 'erase':
      if (
        await confirmAction(
          '清空下载记录？',
          '此操作会移除全部本机记录，下载的媒体文件将保留。',
          '清空记录',
        )
      ) {
        await api('control', { action: 'clear' });
        $('search').value = '';
        await refresh();
        toast('记录已清空');
      }
      break;
    case 'settings':
    case 'setDir':
      for (const key of ['directory', 'audio', 'quality']) $(key).value = state.settings[key] || '';
      proposedTheme = state.theme;
      useTheme(proposedTheme);
      $('settings').showModal();
      if (action === 'setDir') $('directory').select();
      break;
    case 'help':
      $('help').showModal();
      break;
    case 'yes':
      $('confirm').close('yes');
      break;
    case 'dismiss':
      button.closest('dialog').close('no');
      break;
    case 'pick': {
      const result = await api('pick');
      if (result.directory) $('directory').value = result.directory;
      break;
    }
    case 'save': {
      const theme = proposedTheme;
      const data = {
        directory: $('directory').value,
        quality: $('quality').value,
        audio: $('audio').value,
      };
      if (Object.keys(data).some((key) => data[key] !== state.settings[key])) await saveConfig(data);
      if (theme !== state.theme) await saveTheme(theme);
      $('settings').close();
      toast('偏好设置已保存');
      break;
    }
    case 'quit':
      if (
        await confirmAction(
          '停止本地服务？',
          '未完成的任务将取消。再次使用时请重新启动 ClipKoru。',
          '停止服务',
        )
      ) {
        await api('quit');
        quitting = true;
        lineField.processing(false);
        document.body.innerHTML =
          '<div class="stopped"><h2>ClipKoru 已停止</h2><p>现在可以关闭此页面。</p></div>';
      }
      break;
  }
}

document.addEventListener('click', async (e) => {
  const button = e.target.closest('button');
  if (!button || button.dataset.pending) return;
  button.dataset.pending = '1';
  try {
    await act(button);
  } catch (error) {
    toast(error.message, true);
  } finally {
    delete button.dataset.pending;
  }
});
document.addEventListener('pointerdown', (e) => {
  const b = e.target.closest('button');
  if (
    !b ||
    reduceMotion.matches ||
    b.disabled ||
    !b.matches('.primary,.tonal,.chip,nav button,.icon,.segmented button')
  )
    return;
  const bounds = b.getBoundingClientRect();
  const radius = Math.hypot(bounds.width, bounds.height);
  const ripple = document.createElement('i');
  ripple.className = 'ripple';
  Object.assign(ripple.style, {
    left: e.clientX - bounds.left + 'px',
    top: e.clientY - bounds.top + 'px',
    width: radius * 2 + 'px',
    height: radius * 2 + 'px',
  });
  b.append(ripple);
  setTimeout(() => ripple.remove(), 520);
});
for (const [id, key] of [
  ['quickQuality', 'quality'],
  ['quickAudio', 'audio'],
]) {
  $(id).addEventListener('change', async (e) => {
    const data = { ...state.settings, [key]: e.target.value };
    $('quickQuality').disabled = $('quickAudio').disabled = true;
    try {
      await saveConfig(data);
      toast('下载设置已更新');
    } catch (e) {
      syncSettings();
      toast(e.message, true);
    } finally {
      $('quickQuality').disabled = $('quickAudio').disabled = false;
    }
  });
}
$('input').addEventListener('input', onInput);
$('input').addEventListener('keydown', (e) => {
  if (!e.isComposing && (e.ctrlKey || e.metaKey) && e.key === 'Enter') {
    e.preventDefault();
    inspect();
  }
});
$('file').addEventListener('change', (e) => {
  importText(e.target.files[0]);
  e.target.value = '';
});
$('search').addEventListener('input', renderHistory);
const edit = document.querySelector('.edit');
edit.addEventListener('click', (e) => {
  if (e.target === edit || e.target.matches('.write')) $('input').focus();
});
edit.addEventListener('dragover', (e) => {
  e.preventDefault();
  edit.classList.add('drop');
});
edit.addEventListener('dragleave', (e) => {
  if (!edit.contains(e.relatedTarget)) edit.classList.remove('drop');
});
edit.addEventListener('drop', (e) => {
  e.preventDefault();
  edit.classList.remove('drop');
  if (e.dataTransfer.files.length) return importText(e.dataTransfer.files[0]);
  const text = e.dataTransfer.getData('text/plain');
  if (text) appendText(text);
});
window.addEventListener('drop', (e) => e.preventDefault());
window.addEventListener('dragover', (e) => e.preventDefault());
$('options').innerHTML = chooseButtons(Object.keys(labels), selected);
useTheme(state.theme);
async function poll() {
  if (quitting) return;
  await refresh();
  setTimeout(poll, state.jobs.some(active) ? 800 : 3300);
}
poll();
