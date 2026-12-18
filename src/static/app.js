import {$,esc,fmt,icon,logo,anchor,date,metrics,repoUrl} from './ui.js'
import {trend, trendSummary, initCharts} from './charts.js'
import {renderReport, explorer, notes, badge, exportButton, previous} from './report.js'
import {attachDNA,comparisonDNA,exportDNA,markdownDNA} from './dna.js'

const content=$('#content'), dialog=$('#dialog'), input=$('#repo')
const state={examples:[],history:[],catalog:[],report:null,page:'analyze',days:30,pair:[],busy:false}
const lookup=(s,list)=>list.find(r=>[r.name.toLowerCase(),r.alias].includes(s.trim().toLowerCase()))
const isExample=r=>state.examples.includes(r)
const stamp=r=>[`${isExample(r)?'示例快照':'采集时间'} · ${date(r.fetched,true)}`,previous(r)].filter(Boolean).join(' ')
const show=(element,visible)=>{ if(element) element.hidden=!visible }
const keyOf=s=>s.trim().replace(/^https?:\/\/(www\.)?github\.com\//i,'').replace(/\/$/,'').replace(/\.git$/i,'')
function setMode(mode) {
  document.documentElement.dataset.theme=mode
  const dark=mode==='dark', button=$('#mode')
  button.innerHTML=icon(dark?'sun':'moon',20)
  button.title=dark?'切换到浅色模式':'切换到深色模式'
  button.setAttribute('aria-label',button.title)
  try {localStorage.setItem('theme',mode)} catch {}
}
document.querySelectorAll('i[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon,el.dataset.size))
try {setMode(localStorage.getItem('theme')==='dark'?'dark':'light')} catch {setMode('light')}
$('#mode').onclick=()=>setMode(document.documentElement.dataset.theme==='dark'?'light':'dark')
let toastTimer
function toast(msg) {
  const box=$('#toast')
  box.textContent=msg
  box.hidden=false
  clearTimeout(toastTimer)
  toastTimer=setTimeout(()=>box.hidden=true,3300)
}
function notice(msg='',warn=false) {
  const el=$('#notice')
  el.className=warn?'warn':''
  el.innerHTML=msg?`${icon('info')}<span>${esc(msg)}</span><button class="plain icon-btn" aria-label="关闭提示" data-action="dismiss">${icon('x',16)}</button>`:''
  show(el,!!msg)
}
function modal(title,body) {
  dialog.innerHTML=`<div class="card-top"><h2 id="dialog-title">${esc(title)}</h2><button class="plain icon-btn" data-action="close" aria-label="关闭弹窗">${icon('x',20)}</button></div>${body}`
  if(!dialog.open) dialog.showModal()
}
$('#help').onclick=()=>modal('使用帮助',`
 <h3>第一次用，先从示例开始</h3>
 <p>点击首页搜索框下方的项目即可打开示例快照。分析自己的项目时，粘贴公开仓库链接，或输入 <b>vuejs/core</b> 这样的名称，再点「开始分析」。</p>
 <h3>怎样读懂报告</h3>
 <p>项目名称会带你去 GitHub。点击 Stars 等数字，可查看含义和原始页面。把鼠标移到曲线上查看详细数据。下方的「项目解读」会推荐适合先看的文件。</p>
 <p>「活跃」表示采集前 30 天内有提交，「近期有更新」表示最近一次提交距采集时为 31 至 90 天。已归档的仓库会单独标出。活跃度与星标数都不能代表代码质量。</p>
 <h3>项目功能 DNA</h3>
 <p>点击功能标签可以查看具体依据。点击「找相似项目」时，先匹配本机记录和内置快照，再按所选功能搜索 GitHub。候选需包含重点功能，按共同项数除以双方去重后的功能总数排序。星标数和编程语言不计入排名。</p>
 <p>分析依据是公开资料，未运行代码。未识别到某项功能，可能是资料不全。点击「完整对比」可以读取候选项目的完整报告。</p>
 <h3>对比与导出</h3>
 <p>在「项目对比」里选两个项目，可以对照技术栈和维护情况。网页和 Markdown 报告会保存在下载目录的 RepoLens 文件夹。双击网页报告即可离线查看。打印时可以在浏览器里选择保存为 PDF。</p>
 <h3>数据保存在什么地方</h3>
 <p>仅向 GitHub 请求公开信息。最近 30 个分析结果保存在这台电脑上，可在历史记录中删除。10 分钟内再次分析会复用本机报告。点击 ${icon('refresh',14)} 随时获取新数据。</p>
 <p>「—」表示没有获取到相应数据。统计可能有延迟。关闭页面后，本地程序会在约 4 分钟后退出，再次使用时双击打开即可。</p>`)
dialog.addEventListener('click',e=>{
  if(e.target!==dialog) return
  const r=dialog.getBoundingClientRect()
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom) dialog.close()
})
async function api(action,data) {
  let res
  try {
    res=await fetch('/api/'+action,{signal:AbortSignal.timeout(42000),...(data?{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})})
  } catch(err) {
    throw new Error(err.name==='TimeoutError'?'GitHub 响应时间过长，请稍后重试。':'本地服务没有响应，请重新双击打开「GitHub 项目分析与对比」。')
  }
  const value=await res.json()
  if(!res.ok) throw new Error(value.error||'读取数据失败，请稍后重试。')
  return value
}
async function fetchOne(raw,force=false,allowExample=false) {
  const key=keyOf(raw)
  const local=lookup(key,state.history)
  const fallback=local||lookup(key,state.examples)
  if(allowExample && !force && fallback) return {report:fallback}
  try {
    const result=await api('analyze',{repo:raw,force})
    if(!result.warning) state.history=[result.report,...state.history.filter(r=>r.name!==result.report.name)].slice(0,30)
    return result
  } catch(err) {
    if(!force && fallback) return {report:fallback,warning:err.message+' 当前显示的是'+(isExample(fallback)?'示例快照。':'本机历史报告。')}
    throw err
  }
}
function fill(value) {
  input.value=value
  show($('#clear-input'),!!value)
}
input.oninput=()=>show($('#clear-input'),!!input.value)
const compact=matchMedia('(max-width: 580px)')
function updateHint() {
  input.placeholder=compact.matches?'粘贴仓库链接或作者/项目名':'粘贴 GitHub 仓库链接或输入 owner/repo'
}
compact.addEventListener('change',updateHint)
updateHint()
$('#clear-input').onclick=()=>{fill('');input.focus();notice()}
function busy(on) {
  state.busy=on
  $('main').setAttribute('aria-busy',String(on))
  input.readOnly=on
  $('#submit').innerHTML=on?'<i class="spinner"></i>分析中':icon('search',19)+'开始分析'
  document.querySelectorAll('#submit,.examples button,[data-action="refresh"],#compare-form button,#compare-form input,[data-action="reload-pair"]').forEach(b=>b.disabled=on)
  if(on) {
    notice('正在读取 GitHub 公开数据，网络较慢时可能需要一点时间…')
    $('#notice .icon').outerHTML='<i class="spinner"></i>'
  } else notice()
}
function setReport(r) {
  state.report=r
  state.days=30
  fill('')
  if(state.page!=='analyze') location.hash='analyze'
  else render()
  window.scrollTo({top:0,behavior:'instant'})
}
async function run(raw,force=false) {
  if(state.busy) return
  if(!raw.trim()) {input.focus();notice('请先输入公开仓库链接，或点击上方的示例。',true);return}
  busy(true)
  try {
    const {report,warning,cached}=await fetchOne(raw,force)
    busy(false)
    if(state.page!=='analyze') {render();toast(report.name+' 分析完成');return}
    setReport(report)
    if(warning) notice(warning,true)
    else if(report.alias) notice('仓库已更名或转移，当前地址为 '+report.name+'。')
    else if(!report.empty && (!report.activity.length || !report.recent.length || report.commits==null)) notice('部分统计暂未获取，已展示可用数据。稍后可点击刷新重试。')
    else if(report.previous) toast('已更新可用数据，沿用旧数据的项目已标注')
    else toast(cached?'已打开 10 分钟内保存的报告':force?'报告已刷新':'已完成 '+report.name+' 的分析')
  } catch(err) {
    busy(false)
    notice(err.message+(state.report?' 下方仍是 '+state.report.name+' 的报告。':''),true)
    if(!force) input.focus()
  }
}
$('#analyze').onsubmit=e=>{e.preventDefault();run(input.value)}
function showExamples() {
  $('#examples').innerHTML='<span>试试看</span>'+state.examples.map(r=>`<button type="button" class="plain example" data-example="${esc(r.name)}">${logo(r.name,17)}${esc(r.name)}</button>`).join('')
}
function title(title,description,extra='') {
  return `<div class="page-title"><div><h1>${title}</h1><p>${description}</p></div>${extra}</div>`
}
function historyRows(query='') {
  const rows=state.history.filter(r=>r.name.toLowerCase().includes(query.trim().toLowerCase()))
  if(!rows.length) return `<div class="empty">${icon('history',36)}<h2>${state.history.length?'没有找到匹配的项目':'还没有分析记录'}</h2><p>${state.history.length?'可以换个项目名搜索。':'分析过的公开仓库会自动保存在这里。'}</p><a class="primary" href="#analyze">去分析项目${icon('arrow',16)}</a></div>`
  return rows.map(r=>`<div class="history-row">
    <button class="plain history-main" data-view="${esc(r.name)}">${logo(r.name,40)}<span><strong>${esc(r.name)}</strong><small>${date(r.fetched,true)} · ${esc(r.languages[0]?.name||'暂未识别语言')}</small></span></button>
    <div class="history-stats">${icon('star',16)}${fmt(r.stars)}</div>${badge(r)}
    <div class="row-actions"><button class="btn" data-pair="${esc(r.name)}">${icon('compare',16)}对比</button><button class="plain icon-btn" data-remove="${esc(r.name)}" aria-label="删除 ${esc(r.name)}">${icon('trash',17)}</button></div>
  </div>`).join('')
}
function historyPage() {
  content.innerHTML=title('历史记录','本机最多保留最近分析的 30 个公开仓库。',state.history.length?`<button class="btn" data-remove="*">${icon('trash',16)}清空历史</button>`:'')+
    `<article class="card panel history">${state.history.length?`<div class="input-wrap">${icon('search',18)}<input aria-label="搜索历史记录" placeholder="搜索分析过的仓库" id="find"></div>`:''}<div id="history-rows">${historyRows()}</div></article>`
  if($('#find')) $('#find').oninput=e=>$('#history-rows').innerHTML=historyRows(e.target.value)
}
function allOptions() {
  const unique=new Set([...state.history,...state.examples].map(r=>r.name))
  return [...unique].map(name=>`<option value="${esc(name)}"></option>`).join('')
}
function startPair(first) {
  const second=[...state.history,...state.examples].find(r=>r.name!==first.name)
  state.pair=[first,second]
  location.hash='compare'
}
async function comparePeer(first,name) {
  if(state.busy) return
  busy(true)
  try {
    const {report,warning}=await fetchOne(name,false,true)
    if(first.name.toLowerCase()===report.name.toLowerCase()) throw new Error('此仓库已重定向至当前项目。')
    busy(false)
    if(state.page!=='analyze'||state.report!==first) return
    state.pair=[first,report]
    location.hash='compare'
    if(warning) toast(warning)
  } catch(err) {
    busy(false)
    if(state.page==='analyze') modal('暂时无法展开完整对比','<p>'+esc(err.message)+' 你仍可查看两边已识别的功能。</p>')
  }
}
function comparePage() {
  if(!state.pair.length) state.pair=[state.report,state.examples.find(r=>r.name!==state.report.name)]
  const [a,b]=state.pair
  const field=(r,id)=>`<label class="input-wrap">${icon('github',20)}<input id="repo-${id}" aria-label="第${id}个项目" list="options" value="${esc(r.name)}" placeholder="输入仓库链接或作者/项目名" spellcheck="false" required></label>`
  content.innerHTML=title('项目对比','输入两个公开仓库，或从下拉列表选择已保存的报告。')+
    `<form id="compare-form" class="card panel">${field(a,1)}<button type="button" class="plain icon-btn" data-action="swap" aria-label="交换项目">${icon('compare',20)}</button>${field(b,2)}
      <datalist id="options">${allOptions()}</datalist><button type="submit" class="primary">开始对比</button></form>
      <article class="card panel comparison">${compareTable(a,b)}</article>`
  $('#compare-form').onsubmit=e=>{e.preventDefault();compare()}
}
function comparisonRows(a,b) {
  const rows=metrics.map(([k,label])=>[label,fmt(a[k]),fmt(b[k])])
  const sum=r=>r.activity.length?fmt(trendSummary(r).count):'—'
  const tools=r=>Object.keys(r.tools).slice(0,5).join('、')||'—'
  return [...comparisonDNA(a,b),['主要语言',a.languages[0]?.name||'—',b.languages[0]?.name||'—'],['近 30 天提交',sum(a),sum(b)],
    ['最近提交',date(a.recent[0]?.at),date(b.recent[0]?.at)],...rows,['创建日期',date(a.created),date(b.created)],
    ['许可证',a.license||'未识别',b.license||'未识别'],['开发工具',tools(a),tools(b)]]
}
function compareTable(a,b) {
  const stats=r=>trendSummary(r)
  let line='两个项目都可以分别打开报告，了解代码结构和上手方式。'
  if(a.activity.length && b.activity.length) {
    const x=stats(a), y=stats(b)
    line=`各自采集前 30 天，${a.name} 有 ${x.active} 天提交了代码，${b.name} 有 ${y.active} 天。${x.count===y.count?'两者提交次数相同。':(x.count>y.count?a:b).name+' 的提交次数更多。'}`
  }
  const heading=r=>`<th><button class="plain" data-view="${esc(r.name)}">${logo(r.name,31)}${esc(r.name)}</button><small>${stamp(r)}</small></th>`
  return `<div class="card-top"><h2>${icon('compare',21)}对比结果</h2><div class="repo-actions"><button class="btn icon-btn" data-action="reload-pair" title="重新获取两个项目的数据" aria-label="刷新两个项目">${icon('refresh',17)}</button>${exportButton()}</div></div>
      <p class="takeaway">${esc(line)} 功能 DNA 依据公开资料识别，未识别到的功能仍可能存在。</p>
      <table><thead><tr><th>项目</th>${heading(a)}${heading(b)}</tr></thead>
      <tbody>${comparisonRows(a,b).map(([k,x,y],i)=>`<tr><th>${esc(k)}</th>${i===0?`<td colspan="2">${esc(x)}</td>`:`<td>${esc(x)}</td><td>${esc(y)}</td>`}</tr>`).join('')}</tbody></table>`
}
async function compare(force=false) {
  if(state.busy) return
  const values=force?state.pair.map(r=>r.name):[$('#repo-1').value,$('#repo-2').value]
  if(keyOf(values[0]).toLowerCase()===keyOf(values[1]).toLowerCase()) return notice('请选择两个不同的仓库。',true)
  busy(true)
  try {
    const results=await Promise.all(values.map(v=>fetchOne(v,force,true)))
    const pair=results.map(x=>x.report)
    if(pair[0].name===pair[1].name) throw new Error('两个地址指向同一项目，请换一个仓库。')
    state.pair=pair
    busy(false)
    render()
    const warning=results.find(x=>x.warning)?.warning
    if(warning) notice(warning,true)
    else toast('项目对比已更新')
  } catch(err) {busy(false);notice(err.message+' 下方保留上次的对比结果。',true)}
}
function render() {
  state.page=['compare','history'].includes(location.hash.slice(1))?location.hash.slice(1):'analyze'
  document.querySelectorAll('nav a').forEach(a=>a.dataset.route===state.page?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'))
  show($('#hero'),state.page==='analyze')
  if(!state.busy) notice()
  if(state.page==='history') historyPage()
  else if(state.page==='compare') comparePage()
  else {
    content.innerHTML=renderReport(state.report,isExample(state.report),state.days)
    attachDNA($('#dna'),state.report,state,api,comparePeer)
  }
  if(state.busy) busy(true)
}

function markdown() {
  const md=v=>String(v??'').replace(/[\\`*_{}[\]<>|]/g,'\\$&').replace(/[\r\n]+/g,' ')
  const table=rows=>rows.map(row=>'| '+row.map(md).join(' | ')+' |').join('\n')
  if(state.page==='compare') {
    const [a,b]=state.pair
    return `# GitHub 项目分析与对比 · 项目对比\n\n${a.name} · ${stamp(a)}\n\n${b.name} · ${stamp(b)}\n\n${md($('.takeaway').textContent)}\n\n| 项目 | ${md(a.name)} | ${md(b.name)} |\n|---|---|---|\n${table(comparisonRows(a,b))}\n`
  }
  const r=state.report
  return [`# ${md(r.name)} 项目报告`,stamp(r),repoUrl(r),md(r.overview),
    markdownDNA(r,md),
    '## 数据概览','| 指标 | 数值 |\n|---|---|\n'+table([...metrics.map(([k,label])=>[label,fmt(r[k])]),['许可证',r.license||'未识别'],['默认分支',r.branch],['最新版本',r.release?.tag||'—']]),
    '## 语言分布',r.languages.map(v=>`- ${md(v.name)} ${v.percent}%`).join('\n')||'暂未获取',
    '## 项目解读',...notes(r).map(([k,v])=>`### ${k}\n\n${md(v)}`),
    '## 入门文件',Array.from(document.querySelectorAll('.steps>div')).map(el=>{
      const link=el.querySelector('a')
      return `- [${md(link.textContent)}](${link.href}) · ${md(el.lastChild.textContent)}`
    }).join('\n')||'请参考项目首页',
    '## 开发工具',Object.entries(r.tools).map(([tool,file])=>'- '+md(tool)+' · '+md(file)).join('\n')||'未识别',
    '## 最近提交',r.recent.map(c=>`- ${date(c.at)} · [${md(c.message)}](${repoUrl(r)}/commit/${encodeURIComponent(c.sha)})`).join('\n')||'暂未获取',
    '数据来自 GitHub 公开仓库 · 提交趋势按 UTC 统计，未计入合并提交。'].join('\n\n')
}
async function saveReport(kind) {
  const isCompare=state.page==='compare'
  const title=isCompare?'项目对比':state.report.name
  let data
  if(kind==='html') {
    const clone=content.cloneNode(true)
    if(!isCompare) clone.querySelector('#dna').outerHTML=exportDNA(state.report)
    clone.querySelectorAll('.repo-actions,.segments,.expand,.text-btn,.icon-btn,.tip,.targets,.page-title,#compare-form').forEach(n=>n.remove())
    clone.querySelectorAll('.muted').forEach(n=>n.classList.remove('muted'))
    clone.querySelectorAll('button').forEach(button=>{
      const span=document.createElement('span')
      span.className=button.className
      span.innerHTML=button.innerHTML
      button.replaceWith(span)
    })
    if(!isCompare) {
      clone.querySelector('.summary').insertAdjacentHTML('beforeend',`<p class="source">${stamp(state.report)} · 趋势范围为最近 ${state.days===364?'一年':state.days+' 天'}</p>`)
    }
    const css=Array.from(document.styleSheets[0].cssRules,x=>x.cssText).join('\n')
    data=`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><title>GitHub 项目分析与对比 · ${esc(title)}</title><style>${css}\n.summary{margin-top:22px}.plain{cursor:default}</style><body><main class="wrap"><div class="page-title"><h1>GitHub 项目分析与对比 · ${esc(title)}</h1></div>${clone.innerHTML}</main></body></html>`
  } else data=markdown()
  const result=await api('export',{kind,title,data})
  modal('报告已保存',`<p>${kind==='html'?'双击网页文件即可离线查看图表和项目解读。':'可用记事本或 Markdown 编辑器打开这份文字报告。'}</p>
    <p class="file-path">${esc(result.path)}</p>
    <div class="modal-actions"><button class="btn" data-action="close">完成</button>
    <button class="primary" data-action="open-exports">${icon('folder',17)}打开文件夹</button></div>`)
}
async function removeHistory(name) {
  try {
    const data=await api('delete',{repo:name,all:name==='*'})
    state.history=data.history
    if(name==='*'||name===state.report.name) state.report=state.history[0]||state.examples[0]
    state.pair=[]
    dialog.close()
    render()
    toast('已删除本机记录')
  } catch(err) {dialog.close();notice(err.message,true)}
}
function toggleExport(on) {
  show($('#export-menu'),on)
  $('[data-action="export"]')?.setAttribute('aria-expanded',String(on))
}
document.addEventListener('keydown',e=>{if(e.key==='Escape') toggleExport(false)})
document.addEventListener('click',e=>{
  const btn=e.target.closest('button')
  if(!btn || btn.dataset.action!=='export') toggleExport(false)
  if(!btn) return
  const d=btn.dataset, r=state.report
  if(d.example) setReport(lookup(d.example,state.examples))
  if(d.view) setReport(lookup(d.view,state.page==='compare'?state.pair:state.history))
  if(d.pair) startPair(lookup(d.pair,state.history))
  if(d.days) {
    state.days=Number(d.days)
    $('#trend').innerHTML=trend(r,state.days)
    if(e.detail===0) $('#trend [aria-pressed="true"]').focus()
  }
  if(d.tab) $('#explorer').innerHTML=explorer(r,d.tab)
  if(d.metric) {
    const [key,label,,color,tip]=metrics.find(x=>x[0]===d.metric)
    const suffix={stars:'stargazers',forks:'forks',issues:'issues',pulls:'pulls',contributors:'graphs/contributors',commits:'commits'}[key]
    modal(label,`<div class="big-stat ${color}">${fmt(r[key])}</div><p>${tip}${r[key]==null?' 本次没有获取到该项的统计。':''}</p>${anchor(repoUrl(r)+'/'+suffix,'查看 GitHub 原始页面 '+icon('external',15),'link')}`)
  }
  if(d.tool) modal(d.tool,`<p>根据仓库内的 <b>${esc(r.tools[d.tool])}</b> 识别。依赖清单可能包含开发、构建和测试工具。</p>`)
  if(d.remove) modal('删除本机记录',`<p>确定删除${d.remove==='*'?'全部历史报告':esc(d.remove)+' 的历史报告'}吗？此操作不会影响 GitHub 仓库。</p><div class="modal-actions"><button class="btn" data-action="close">取消</button><button class="primary danger" data-confirm="${esc(d.remove)}">确定删除</button></div>`)
  if(d.confirm) removeHistory(d.confirm)
  switch(d.action) {
    case 'dismiss':notice();break
    case 'close':dialog.close();break
    case 'refresh':run(r.name,true);break
    case 'reload-pair':compare(true);break
    case 'add-compare':startPair(r);break
    case 'swap': {
      const a=$('#repo-1'), b=$('#repo-2')
      ;[a.value,b.value]=[b.value,a.value]
      compare()
      break
    }
    case 'expand':$('#explorer').innerHTML=explorer(r,'tree',btn.getAttribute('aria-expanded')!=='true');break
    case 'languages':modal('语言分布',`<p>占比来自 GitHub 按代码字节数统计的语言数据。比例经过四舍五入，合计可能略有差异。图中最多显示六项，较小的项合并为「其他」。</p>${r.languages.map(l=>`<div class="lang-row"><span>${esc(l.name==='Other'?'其他':l.name)}</span><b>${l.percent}%</b></div>`).join('')}`);break
    case 'export':toggleExport($('#export-menu').hidden);break
    case 'html':case 'md':saveReport(d.action).catch(err=>modal('导出未完成','<p>'+esc(err.message)+'</p>'));break
    case 'open-exports':api('open-exports',{}).then(()=>dialog.close()).catch(err=>modal('打开文件夹','<p>'+esc(err.message)+'</p>'));break
    case 'print':window.print();break
    case 'retry':location.reload();break
  }
})
async function init() {
  try {
    const data=await api('state')
    state.examples=data.examples
    state.catalog=data.catalog||[]
    state.history=data.history
    state.report=state.history[0]||state.examples[0]
    showExamples()
    render()
    if(data.warning) notice(data.warning,true)
    initCharts(content)
    document.querySelector('header').addEventListener('click',e=>{
      if(e.target.closest('a')?.hash==='#analyze' && state.page==='analyze') {
        e.preventDefault()
        window.scrollTo({top:0,behavior:'instant'})
      }
    })
    window.addEventListener('hashchange',()=>{
      render()
      window.scrollTo({top:0,behavior:'instant'})
    })
    window.setInterval(()=>fetch('/api/ping').catch(()=>{}),45000)
  } catch(err) {
    content.innerHTML=`<div class="card empty"><h2>无法读取本机报告</h2><p>${esc(err.message)}</p><button class="btn" data-action="retry">重新加载</button></div>`
  }
}
init()

