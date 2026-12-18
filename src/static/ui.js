// Local icons and formatters. All text from repositories is escaped at render time.
const paths = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  compare: 'M3 7h15m-4-4 4 4-4 4m7 6H6m4-4-4 4 4 4',
  history:'M3 12a9 9 0 1 0 2.5-6.3L3 8m0-5v5h5m4-1v5l3 2',
  help:'<circle cx="12" cy="12" r="9.2"/><path d="M9.2 9a2.84 2.84 0 1 1 4.5 2.4c-1 .7-1.7.9-1.7 2.3M12 17h.01"/>',
  moon:'M20.8 13.4a9 9 0 0 1-10.2-10.2 9 9 0 1 0 10.2 10.2Z',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2m10-10h-2M4 12H2m17-7-1.5 1.5m-11 11L5 19M5 5l1.5 1.5m11 11L19 19"/>',
  github:'<path fill="currentColor" stroke="none" d="M12 .75a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2.21c-3.21.7-3.88-1.36-3.88-1.36-.53-1.33-1.29-1.68-1.29-1.68-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.18 1.77 1.18 1.03 1.77 2.72 1.26 3.38.96.1-.75.4-1.26.73-1.55-2.56-.29-5.25-1.28-5.25-5.69 0-1.26.45-2.29 1.19-3.09-.12-.29-.51-1.46.11-3.04 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.78 0c2.2-1.49 3.17-1.18 3.17-1.18.62 1.58.23 2.75.11 3.04.74.8 1.19 1.83 1.19 3.09 0 4.42-2.7 5.4-5.27 5.69.42.36.79 1.06.79 2.14v3.22c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .75Z"/>',
  search:'<circle cx="10.6" cy="10.6" r="7.5"/><path d="m16.2 16.2 5 5"/>',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  down:'m6 9 6 6 6-6', right:'m9 6 6 6-6 6', x:'M6 6l12 12M18 6 6 18',
  external:'M14 4h6v6m0-6L10 14m0-9H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-4',
  refresh:'M20 10a8 8 0 0 0-13.7-4L4 8m0-5v5h5M4 14a8 8 0 0 0 13.7 4l2.3-2m0 5v-5h-5',
  star:'m12 2.4 3 6.1 6.8 1-4.9 4.8 1.15 6.7L12 17.85 5.95 21l1.15-6.7-4.9-4.8 6.8-1Z',
  fork:'<circle cx="6" cy="5" r="2.4"/><circle cx="18" cy="5" r="2.4"/><circle cx="12" cy="19" r="2.4"/><path d="M6 7.5V9a3 3 0 0 0 3 3h6a3 3 0 0 0 3-3V7.5M12 12v4.5"/>',
  issue:'<circle cx="12" cy="12" r="9"/><path d="M12 8v4m0 4h.01" stroke-width="2.3"/>',
  users:'<circle cx="9" cy="8" r="3.7"/><path d="M2.4 20v-1.4a4 4 0 0 1 4-4h5.2a4 4 0 0 1 4 4V20m0-15.5a3.7 3.7 0 0 1 0 7.1m2 3.2a4 4 0 0 1 3.9 4V20"/>',
  commit:'<circle cx="12" cy="12" r="5.2"/><path d="M2 12h4.7m10.6 0H22"/>',
  chart:'M3 3v16a2 2 0 0 0 2 2h16M7 14l4-5 4 3 6-7',
  pie:'M10 3.5a9 9 0 1 0 10.5 10.7H10ZM14 2v8h8a9 9 0 0 0-8-8Z',
  code:'m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',
  file:'M13.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zm0 0v6H20M8 13h8m-8 4h6',
  folder:'M3 19V5c0-1 .6-1.5 1.6-1.5H10L12.4 6H20c1 0 1.5.5 1.5 1.5V19c0 1-.5 1.5-1.5 1.5H4.6C3.6 20.5 3 20 3 19Z',
  scales:'M12 3v17m-4 1h8M3 7l9-2 9 2M5 7l-3.5 8a5 5 0 0 0 7 0zm14 0-3.5 8a5 5 0 0 0 7 0z',
  book:'M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1Zm0 0v14',
  branch:'<circle cx="6" cy="18" r="3"/><circle cx="18" cy="6" r="3"/><path d="M6 3v12m3 3h2a7 7 0 0 0 7-7V9"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  tag:'M3 3h9l9 9a1.5 1.5 0 0 1 0 2L14 21a1.5 1.5 0 0 1-2 0l-9-9ZM7.5 7.5h.01',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9h.01" stroke-width="2.2"/>',
  arrow:'M4 12h16m-6-6 6 6-6 6', trash:'M3 6h18m-12 0V3h6v3M5 6l1 15h12l1-15m-9 5v5m4-5v5',
  print:'M6 8V3h12v5M6 17H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2M6 14h12v7H6ZM18 11h.01',
  layers:'m12 3 10 5-10 5L2 8Zm-10 9 10 5 10-5M2 16l10 5 10-5',
  check:'M5 12l5 5L20 6',
}
export function icon(name, size=18) {
  const path = paths[name] || paths.info
  return `<svg aria-hidden="true" class="icon" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${path.startsWith('<') ? path : `<path d="${path}"/>`}</svg>`
}
export const $ = s => document.querySelector(s)
export const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
export const fmt = v => v == null ? '—' : Number(v).toLocaleString('en-US')
export const date = (s,time=false) => {
  if (!s || isNaN(Date.parse(s))) return '—'
  const d = new Date(s), p = v => String(v).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}${time ? ` ${p(d.getHours())}:${p(d.getMinutes())}` : ''}`
}
export function anchor(href, text, cls='') {
  if(!/^https?:\/\//i.test(href)) return text
  return `<a class="${cls}" href="${esc(href)}" target="_blank" rel="noopener noreferrer">${text}</a>`
}
export const repoUrl = r => 'https://github.com/' + r.name
export function logo(name, size=20) {
  const key = name.toLowerCase()
  let mark
  if(key==='vercel/next.js') mark='<circle cx="12" cy="12" r="12" fill="#111319"/><path d="M7.3 17V7l10.9 14.8M16.3 7v7.9" stroke="#fff" stroke-width="1.75" fill="none"/>'
  if(key==='facebook/react'||key==='react/react') mark='<g fill="none" stroke="#13bce9" stroke-width="1.2"><ellipse cx="12" cy="12" rx="11" ry="4.2"/><ellipse transform="rotate(60 12 12)" cx="12" cy="12" rx="11" ry="4.2"/><ellipse transform="rotate(-60 12 12)" cx="12" cy="12" rx="11" ry="4.2"/></g><circle cx="12" cy="12" r="2.2" fill="#13bce9"/>'
  if(key.startsWith('vuejs/')) mark='<path fill="#3dba88" d="M0 2h5l7 12L19 2h5L12 23Z"/><path fill="#34495e" d="M5 2h4.4L12 6.5 14.6 2H19l-7 12Z"/>'
  if(key==='microsoft/vscode') mark='<path fill="#0877bf" d="m1 7 3-2 17 13-5 3Z"/><path fill="#148fe5" d="M1 17 16 3l5 3L4 19Z"/><path fill="#27abf2" d="m16 1 6 3v16l-6 3Z"/>'
  if(!mark) return `<span class="initial" aria-hidden="true" style="width:${size}px;height:${size}px;font-size:${size*.48}px">${esc((name.split('/')[1]||name).slice(0,1).toUpperCase())}</span>`
  return `<svg class="logo" aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24">${mark}</svg>`
}
export const metrics = [
  ['stars','Stars','star','gold','点过星标、收藏这个仓库的人数。'],
  ['forks','Forks','fork','blue','其他人在 GitHub 上创建的项目副本数量。'],
  ['issues','开放 Issues','issue','green','还未关闭的问题和建议，也可能包含功能请求。'],
  ['pulls','开放 PRs','branch','purple','等待讨论或合并的代码修改请求。'],
  ['contributors','贡献者','users','orange','GitHub 统计的代码贡献者人数，可能包含机器人。'],
  ['commits','提交次数','commit','teal','默认分支上的历史提交总数，包含合并提交。'],
]
