import {esc, icon, anchor, date, logo, repoUrl} from './ui.js'

const diagram=`<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-width="1.9" class="icon" aria-hidden="true">
  <path d="M3 15l6 6M5 12l7 7M12 5l7 7M15 3l6 6" stroke="#42bdc5"/>
  <path d="M3 21C1 6 22 18 20 3M3 4c15-2 3 19 18 17" stroke="currentColor"/></svg>`

const labels=list=>list.map(x=>x.label).join('、')
const byId=list=>new Set(list.map(x=>x.id))
const lower=name=>name.toLowerCase()

export function difference(first,second) {
  const a=first.dna??[], b=second.dna??[]
  const left=byId(a),right=byId(b)
  return {
    shared:a.filter(x=>right.has(x.id)),
    onlyFirst:a.filter(x=>!right.has(x.id)),
    onlySecond:b.filter(x=>!left.has(x.id))
  }
}

export function rankMatches(subject,catalog,remote,local,focus='') {
  if(!subject.dna?.length) return []
  const entries=new Map()
  const excluded=new Set([subject.name,subject.alias].filter(Boolean).map(lower))
  for(const [rows,source] of [[catalog,'内置快照'],[remote,'GitHub'],[local,'本机报告']]) {
    for(const r of rows) {
      const name=lower(r.name)
      if(excluded.has(name)||excluded.has(lower(r.alias||''))||r.archived||r.fork||!r.dna?.length) continue
      const prior=entries.get(name)
      // Keep full evidence when an online result only has a title and topics.
      if(prior && source==='GitHub' && !r.dna_sources?.includes('README')) continue
      entries.set(name,{report:r,source})
    }
  }
  const results=[]
  for(const {report,source} of entries.values()) {
    const diff=difference(subject,report)
    if(!diff.shared.some(x=>x.id===(focus||subject.dna[0].id))) continue
    const union=subject.dna.length+diff.onlySecond.length
    const score=diff.shared.length/union
    results.push({report,source,...diff,score})
  }
  return results.sort((a,b)=>b.score-a.score||b.shared.length-a.shared.length||a.report.name.localeCompare(b.report.name)).slice(0,6)
}

function evidenceUrl(r,p) {
  const base=repoUrl(r)
  const revision=r.revision||r.branch||'HEAD'
  if(p.source==='目录'||p.source==='README') {
    const path=p.source==='目录'?p.text:r.readme_path||r.guide?.readme
    if(path) {
      const type=p.source==='README'||/\.(py|ts|js|rs|go)$/.test(path)?'blob':'tree'
      return base+'/'+type+'/'+encodeURIComponent(revision)+'/'+path.split('/').map(encodeURIComponent).join('/')
    }
    return base+'#readme'
  }
  return base
}

function proofRows(r,features) {
  return features.map(x=>`<div class="dna-proof">
    <div><b>${esc(x.label)}</b><p>${esc(x.detail)}</p></div>
    <div>${x.proof.map(p=>`<div class="dna-cite">${anchor(evidenceUrl(r,p),esc(p.source)+icon('external',12),'link')}<span>${esc(p.text)}</span></div>`).join('')}</div></div>`).join('')
}
function dataNote(r) {
  if(r.empty) return '空仓库暂无可分析的功能。'
  if(r.dna_legacy) return '旧报告仅使用已保存的资料。刷新仓库可重新读取项目说明。'
  const sources=(r.dna_sources||[]).join('、')
  return sources?`根据${esc(sources)}识别，未运行项目。未识别到的功能仍可能存在。`:'当前公开资料不足，稍后可尝试刷新。'
}

export function panel(r) {
  const list=r.dna||[]
  const toolbar=`<div class="dna-buttons">
    <button class="plain" data-dna="proof" aria-expanded="false">查看依据 ${icon('down',14)}</button>
    <button class="btn dna-go" data-dna="find" aria-expanded="false">${icon('search',16)}找相似项目</button></div>`
  const chips=list.map((x,i)=>`<button class="dna-chip" data-trait="${i}" aria-pressed="false" title="${esc(x.detail)} 点击查看依据"><i></i>${esc(x.label)}</button>`).join('')
  return `<article class="card dna-panel" id="dna">
    <div class="card-top"><h2>${diagram}项目功能 DNA ${list.length?`<span class="dna-count">${list.length} 项</span>`:''}</h2>${list.length?toolbar:''}</div>
    ${list.length?`<div class="dna-chips">${chips}</div>`:'<p class="dna-note">暂未识别出具体功能。'+dataNote(r)+'</p>'}
    <div class="dna-drawer" hidden></div></article>`
}

function candidateRow(match,total) {
  const r=match.report, url=repoUrl(r)
  return `<section class="dna-peer">
    <div class="dna-row">
     ${logo(r.name,34)}
     <div class="dna-peer-name">${anchor(url,esc(r.name)+icon('external',14),'link')}<small>${match.source} · ${date(r.fetched)}</small></div>
     <strong>相似度 ${Math.round(match.score*100)}%<small>共同 ${match.shared.length} / ${total} 项</small></strong>
     <button class="btn" data-peer="${esc(r.name)}">${icon('compare',16)}完整对比</button>
    </div>
    <div class="dna-diff"><span>共同功能</span><p>${esc(labels(match.shared))}</p></div>
    ${match.onlySecond.length?`<div class="dna-diff plus"><span>对方另识别出</span><p>${esc(labels(match.onlySecond))}</p></div>`:''}
    <details><summary>查看匹配依据</summary>${proofRows(r,r.dna)}</details>
  </section>`
}

// Each mounted panel owns its requests. A late response cannot replace a newer search.
export function attachDNA(root,r,context,api,onCompare) {
  if(!root||!r.dna?.length) return
  const drawer=root.querySelector('.dna-drawer'), proof=root.querySelector('[data-dna=proof]'), find=root.querySelector('[data-dna=find]')
  let mode='', requestId=0
  function open(which) {
    ++requestId
    mode=which
    drawer.hidden=!which
    proof.setAttribute('aria-expanded',String(which==='proof'))
    find.setAttribute('aria-expanded',String(which==='find'))
    find.innerHTML=which==='find'?icon('x',16)+'收起相似项目':icon('search',16)+'找相似项目'
    root.querySelectorAll('[data-trait]').forEach((el,i)=>el.setAttribute('aria-pressed',String(which==='trait'+i)))
    if(!which) drawer.innerHTML=''
  }
  function showProof(index) {
    const key=index===null?'proof':'trait'+index
    if(mode===key) return open('')
    open(key)
    drawer.innerHTML=`<p class="dna-note">${dataNote(r)}</p>${proofRows(r,index===null?r.dna:[r.dna[index]])}${index===null?'':`<button class="text-btn" data-focus="${index}">查找也有此功能的项目 ${icon('arrow',16)}</button>`}`
  }
  async function search(index,force=false) {
    open('find')
    const id=requestId
    const chosen=r.dna[index]
    const showPeers=(items)=>rankMatches(r,context.catalog,items,[...context.examples,...context.history],chosen.id)
    const rows=matches=>matches.map(m=>candidateRow(m,r.dna.length)).join('')
    const local=showPeers([])
    drawer.innerHTML=`<div class="dna-filter">
       <label>重点匹配 <select aria-label="重点匹配的功能">${r.dna.map((x,i)=>`<option value="${i}" ${i===index?'selected':''}>${esc(x.label)}</option>`).join('')}</select></label>
       <span class="dna-note">相似度 = 共同功能数 ÷ 两边识别出的功能总数（去重）</span>
     </div><div class="dna-progress" role="status"><i class="spinner"></i>已查本机，正在搜索 GitHub…</div>
     <div class="dna-results">${rows(local)}</div>`
    const progress=drawer.querySelector('.dna-progress'),results=drawer.querySelector('.dna-results')
    let response, error=''
    try {response=await api('similar',{feature:chosen.id,force})} catch(err) {error=err.message}
    if(requestId!==id||!root.isConnected) return
    const matches=showPeers(response?.candidates||[])
    const note=error?esc(error)+' 已保留本机匹配。':`本机记录与 GitHub 候选已合并，显示 ${matches.length} 个结果。${response.cached?'已复用最近 10 分钟内的搜索。':''}`
    progress.innerHTML=note+` <button class="text-btn" data-retry="${index}">${icon('refresh',13)}重新搜索</button>`
    const before=new Set(Array.from(results.querySelectorAll('details[open]'),n=>n.closest('section').querySelector('[data-peer]').dataset.peer))
    results.innerHTML=matches.length?rows(matches):'<p class="dna-note">没有找到有共同依据的其他项目。可以切换上方的重点功能再试。</p>'
    results.querySelectorAll('section').forEach(n=>{n.querySelector('details').open=before.has(n.querySelector('[data-peer]').dataset.peer)})
  }
  root.addEventListener('change',e=>{if(e.target.matches('select')) search(+e.target.value)})
  root.addEventListener('click',async e=>{
    const target=e.target.closest('button')
    if(!target) return
    const data=target.dataset
    if(data.dna==='proof') showProof(null)
    else if(data.dna==='find') mode==='find'?open(''):search(mode.startsWith('trait')?Number(mode.slice(5)):0)
    else if('trait' in data) showProof(+data.trait)
    else if('focus' in data) search(+data.focus)
    else if('retry' in data) search(+data.retry,true)
    else if(data.peer && !context.busy) {
      const prior=target.innerHTML
      target.disabled=true
      target.innerHTML='<i class="spinner"></i>读取报告'
      try {await onCompare(r,data.peer)} finally {target.disabled=false;target.innerHTML=prior}
    }
  })
}

export function comparisonDNA(a,b) {
  const {shared,onlyFirst,onlySecond}=difference(a,b)
  const ready=a.dna?.length && b.dna?.length
  return [['共同识别的功能',ready?(labels(shared)||'暂未发现共同项'):'资料不足',ready?(labels(shared)||'暂未发现共同项'):'资料不足'],
          [ready?'各自另识别的功能':'已识别的功能',labels(onlyFirst)||'—',labels(onlySecond)||'—']]
}
export function exportDNA(r) {
  return `<article class="card dna-panel"><h2>${diagram}项目功能 DNA</h2><p class="dna-note">${dataNote(r)}</p>${proofRows(r,r.dna||[])||'暂未识别到具体功能。'}</article>`
}
export function markdownDNA(r,md) {
  return ['## 项目功能 DNA',dataNote(r),...(r.dna||[]).map(x=>`### ${md(x.label)}\n\n${md(x.detail)}\n\n${x.proof.map(p=>`- [${p.source}](${evidenceUrl(r,p)}) · ${md(p.text)}`).join('\n')}`)].join('\n\n')
}
