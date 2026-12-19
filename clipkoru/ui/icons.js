'use strict';
// Small, local SVG icon set. A separate sprite keeps the platform marks intact.
const artPaths = {
  add: 'M5 12h14M12 5v14',
  queue: 'M4 5h16M4 11h9M4 17h6M18 11v10m-4-4 4 4 4-4',
  history: 'M3 10a9.2 9.2 0 1 1 1.7 7.6M3 5v5h5m4-3v5l3.6 2',
  link: 'M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 1 0-7.1-7.1L11.7 5M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 1 0 7.1 7.1l1.7-1.7',
  edit: 'm16 4 1.5-1.5a1.5 1.5 0 0 1 2.1 0l1.9 1.9a1.5 1.5 0 0 1 0 2.1L7.8 20.2 3 21l.8-4.8L16 4Zm-1.2 1.2 4 4',
  folder:
    'M3 17V6a2 2 0 0 1 2-2h4l2.4 2.5H18a2 2 0 0 1 2 2V10m-17 7c0 2 .5 3 2.5 3H18q2 0 2.5-2l1.7-6q.5-2-1.5-2h-13q-2 0-2.5 2L3 18',
  paste:
    'M8 5H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2M10 3h4q2 0 2 2t-2 2h-4Q8 7 8 5t2-2Zm-2 9h8m-8 4h5',
  import: 'M13 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9l-7-7Zm0 0v7h7m-8 9v-6m-3 3 3-3 3 3',
  moon: 'M20.8 14.1A9 9 0 0 1 9.9 3.2a9 9 0 1 0 10.9 10.9Z',
  sun: 'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4',
  monitor: 'M4 4h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V6q0-2 2-2Zm8 14v3m-4 0h8',
  settings:
    'M9.5 4 10 2h4l.5 2 2.2 1.3 2.1-.6 2.3 3.6-1.6 1.6v4.2l1.6 1.6-2.3 3.6-2.1-.6-2.2 1.3-.5 2h-4l-.5-2-2.2-1.3-2.1.6-2.3-3.6 1.6-1.6V9.9L2.9 8.3l2.3-3.6 2.1.6ZM15.2 12a3.2 3.2 0 1 1-6.4 0 3.2 3.2 0 1 1 6.4 0',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM9 9a3 3 0 1 1 4 3q-1 .5-1 2m0 3v.1',
  video: 'M5 4.5h14q2.5 0 2.5 2.5v10q0 2.5-2.5 2.5H5q-2.5 0-2.5-2.5V7Q2.5 4.5 5 4.5ZM10 9l5 3-5 3Z',
  image:
    'M6 3h12q3 0 3 3v12q0 3-3 3H6q-3 0-3-3V6q0-3 3-3ZM3 17l5-5 4 4 4-5 5 5M10 8a1.4 1.4 0 1 1-2.8 0 1.4 1.4 0 1 1 2.8 0',
  cover: 'M3 8V5q0-2 2-2h3m8 0h3q2 0 2 2v3M3 16v3q0 2 2 2h3m8 0h3q2 0 2-2v-3M7 8h10v8H7Z',
  audio: 'M9 17V6l11-3v11M9 17q0 3-3.5 3T2 17.5 5.5 15H9m11-1q0 3-3.5 3T13 14.5t3.5-2.5H20',
  quality:
    'M5 4.5h14a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3v-9a3 3 0 0 1 3-3ZM6.5 9v6m4-6v6m-4-3h4m3-3h1.7q2.5 0 2.5 3t-2.5 3h-1.7Z',
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  chevron: 'm9 6 6 6-6 6',
  down: 'm6 9 6 6 6-6',
  close: 'M6 6l12 12M6 18 18 6',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6',
  trash: 'M3 6h18m-12 0V3h6v3M5 6l1 14q0 1 2 1h8q2 0 2-1l1-14m-9 4v7m4-7v7',
  download: 'M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
  refresh: 'M20 9a8.5 8.5 0 1 0 0 6M20 4v5h-5',
  loader: 'M21 12a9 9 0 1 1-9-9',
  stop: 'M21 12A9 9 0 1 1 3 12a9 9 0 0 1 18 0ZM9 9h6v6H9Z',
  check: 'M4 12l5 5L20 6',
  error: 'M12 7.5v5m0 4v.1M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0Z',
  done: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM7.5 12l3.2 3.2 6-6.5',
  inbox: 'M3 13l3.5-9H17l4 9m-18 0h5l1 3h6l1-3h5v6q0 2-2 2H5q-2 0-2-2Z',
};
const icon = (name) =>
  '<svg viewBox="0 0 24 24" aria-hidden="true" class="ico ' +
  (name === 'loader' ? 'spin' : '') +
  '"><path d="' +
  artPaths[name] +
  '"/></svg>';
const sites = {
  抖音: '<rect width="24" height="24" rx="6" fill="#17171b"/><path fill="#20f6ed" d="M11.7 4H15q0 3 4 3.9V11q-2 0-4-1.5v5.8A5.2 5.2 0 1 1 10 10v3.1a2.1 2.1 0 1 0 1.7 2Z"/><path fill="#ff244f" d="M13 5h3q0 3 4 3.7v3.2q-2.5-.25-4-1.6V16A5.1 5.1 0 1 1 11 11v3a2 2 0 1 0 2 2Z"/><path fill="#fff" d="M12.5 4.6h2.7q.5 3 4.1 3.9V11q-2.4-.2-4-1.65v6A4.9 4.9 0 1 1 10.3 10.6v2.8a2.2 2.2 0 1 0 2.2 2Z"/>',
  小红书:
    '<rect width="24" height="24" rx="6" fill="#ff2442"/><text x="12" y="15.1" text-anchor="middle" textLength="21" lengthAdjust="spacingAndGlyphs" font-family="Microsoft YaHei UI,sans-serif" fill="white" font-size="8" font-weight="bold">小红书</text>',
  哔哩哔哩:
    '<rect width="24" height="24" rx="6" fill="#fb7299"/><g fill="none" stroke="white" stroke-width="1.85" stroke-linecap="round"><rect x="4.4" y="7.8" width="15.2" height="11.3" rx="3.3"/><path d="m8 4.4 3 3.4m5-3.4-3 3.4m-4 4.9v2.1m6-2.1v2.1"/></g>',
  X: '<rect width="24" height="24" rx="6" fill="#121416"/><path fill="white" d="M4.7 5H9l10.2 14H15Zm2.2 1.2L15.7 18H17L8.4 6.2Z" fill-rule="evenodd"/><path stroke="white" stroke-width="1.5" d="M18.5 5l-6 7M11 12.6L5 19"/>',
};
const siteIcon = (name) =>
  Object.hasOwn(sites, name)
    ? '<svg class="platform" viewBox="0 0 24 24" aria-hidden="true">' + sites[name] + '</svg>'
    : '';
document.querySelectorAll('[data-icon]').forEach((el) => (el.outerHTML = icon(el.dataset.icon)));
document.getElementById('platforms').innerHTML = Object.keys(sites)
  .map((name) => '<span>' + siteIcon(name) + name + '</span>')
  .join('');
