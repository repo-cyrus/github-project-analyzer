import {esc, fmt, icon, anchor, logo, date, metrics, repoUrl} from './ui.js'
import {trend, languages, trendSummary} from './charts.js'
import {panel} from './dna.js'

export function status(r) {
  const age = (Date.parse(r.fetched)-Date.parse(r.recent[0]?.at))/86400000
  if(r.archived) return ['已归档','quiet']
  if(r.empty) return ['空仓库','quiet']
  if(age<=30) return ['活跃','live']
  if(age<=90) return ['近期有更新','live']
  if(age>90) return ['更新较少','quiet']
  return ['公开仓库','quiet']
}
export function badge(r) {
  const [title,cls] = status(r)
  return `<span class="badge ${cls}">${title}</span>`
}
export function previous(r) {
  const names=Object.fromEntries(metrics.map(([key,label])=>[key,label]))
  Object.assign(names,{recent:'最近提交',activity:'提交趋势',languages:'语言分布'})
  const groups=new Map()
  for(const [key,time] of Object.entries(r.previous||{})) {
    if(!groups.has(time)) groups.set(time,[])
    groups.get(time).push(names[key]||key)
  }
  return Array.from(groups,([time,labels])=>labels.join('、')+' 沿用 '+date(time,true)+' 的数据。').join(' ')
}
function fileLink(r,path,text) {
  if(!path) return ''
  const dir = r.files.some(x=>x.path===path && x.dir)
  const url=repoUrl(r)+(dir?'/tree/':'/blob/')+encodeURIComponent(r.branch||'HEAD')+'/'+path.split('/').map(encodeURIComponent).join('/')
  return anchor(url,text??esc(path)+icon('external',13),'link')
}
export function exportButton() {
  return `<div class="export"><button class="btn" data-action="export" aria-expanded="false" aria-controls="export-menu">${icon('download',17)}导出报告${icon('down',14)}</button>
   <div id="export-menu" hidden><button data-action="html">${icon('file',17)}网页报告 (.html)</button><button data-action="md">${icon('code',17)}Markdown (.md)</button><button data-action="print">${icon('print',17)}打印 / 保存 PDF</button></div></div>`
}
function top(r,example) {
  const [owner,repo]=r.name.split('/')
  const cards=metrics.map(([k,label,glyph,color,tip])=>`<button class="metric plain" data-metric="${k}" title="${tip}">
      <span class="tile ${color}">${icon(glyph,23)}</span>
      <span class="stat"><span>${label}</span><strong>${fmt(r[k])}${k==='issues' && r[k]===5001?'+':''}</strong></span></button>`).join('')
  return `<article class="card summary">
   <div class="repo-head">
    <div class="repo-id">${logo(r.name,54)}
    <div class="repo-copy"><div class="repo-title">${anchor(repoUrl(r),`<span>${esc(owner)}<em>/</em><b>${esc(repo)}</b></span>${icon('external',17)}`,'repo-name')}${badge(r)}</div>
    <p title="${esc(r.description)}">${esc(r.overview)}</p></div></div>
    <div class="repo-actions">
      <small title="数据采集于 ${date(r.fetched,true)}">${example?'示例快照':'更新于'} · ${date(r.fetched,true).slice(5)}</small>
      <button class="btn icon-btn" data-action="refresh" title="从 GitHub 重新获取数据" aria-label="刷新分析">${icon('refresh',17)}</button>${exportButton()}
    </div>
   </div>
   <div class="metrics">${cards}</div>
  </article>`
}
export function notes(r) {
  const {count,list,active}=trendSummary(r)
  const primary=r.languages[0]
  const last = r.recent[0]
  const state = status(r)[0]
  const about = r.category?`从简介和标签看，这可能是一个${r.category}。`:''
  const tech = primary?`${primary.name} 占代码量的 ${primary.percent.toFixed(1)}%。${primary.percent>=50?'想读懂源码，可以先熟悉这门语言。':r.languages[1]?'阅读源码时也会接触到 '+r.languages[1].name+'。':''}`:'暂无可用的代码语言统计。'
  const activity=list.length?`最近 ${list.length} 天里，有 ${active} 天提交了代码，共 ${fmt(count)} 次。`:'GitHub 暂未提供提交趋势。'
  const update=last?`最近一次提交在 ${date(last.at)}。`:''
  const tip=r.archived?'项目已归档，建议先找仍在维护的替代项目。':r.empty?'仓库还没有内容。':state==='更新较少'?'最近 90 天没有新提交，使用前建议查看未关闭的问题。':r.release?`可先阅读 ${r.release.tag} 的版本说明，了解最近的改动。`:''
  return [['技术特点',about+tech],['维护情况',activity+update+tip]]
}
function startSection(r) {
  const match = r.headings.find(h=>/^(getting started|quick ?start|install(ation)?|usage|setup|start here|快速开始|快速上手|安装|使用方法|入门|开始使用)$/i.test(h.trim()))
  if(!match) return ''
  const url=repoUrl(r)+'#'+encodeURIComponent(match.trim().toLowerCase().replaceAll(' ','-'))
  return anchor(url,esc(match)+icon('external',13),'link')
}
function guide(r) {
  const tools=Object.entries(r.tools).map(([k,v])=>`<button class="tool" title="识别依据 · ${esc(v)}" data-tool="${esc(k)}">${esc(k)}</button>`).join('')
  const g=r.guide
  const start=startSection(r)
  const steps=[
    [g.readme,start?'直接阅读入门章节':'查看项目说明和用法'],
    [g.examples || g.docs,g.examples?'从现成示例了解用法':'查看更完整的使用文档'],
    [g.source,'阅读核心实现'],
    [g.contribute,'了解如何参与贡献'],
  ].filter(s=>s[0]).slice(0,3)
  return `<article class="card panel guide">
    <div class="card-top"><h2>${icon('book',21)}项目解读</h2><button class="text-btn" data-action="add-compare">${icon('compare',17)}与其他项目对比</button></div>
    ${notes(r).map(([title,text])=>`<h3>${title}</h3><p>${esc(text)}</p>`).join('')}
    <h3>从哪里开始看</h3>
    <div class="steps">${steps.map(([path,why],i)=>`<div><span>${i+1}</span>${path===g.readme&&start?start:fileLink(r,path)}${why}</div>`).join('') || '未识别到常见的入门文件。可以从仓库首页查看项目说明。'}</div>
    ${tools?`<h3>识别到的开发工具</h3><div class="tools">${tools}</div>`:''}
    </article>`
}
export function details(r) {
  const url=repoUrl(r)
  const license=r.license && r.license!=='NOASSERTION'?r.license:'未识别'
  const rows=[
    ['branch','默认分支',esc(r.branch||'—')],
    ['clock','创建时间',date(r.created)],
    ['commit','最近提交',date(r.recent[0]?.at,true)],
    ['tag','最新版本',anchor(url+'/releases',esc(r.release?.tag || (r.releases===0?'暂无发布':'查看版本'))+icon('external',14),'link')],
    ['scales','许可证',r.guide.license?fileLink(r,r.guide.license,esc(license)+icon('external',14)):esc(license)],
    ['github','仓库类型','公开'+(r.fork?' · 派生仓库':'')+(r.archived?' · 已归档':'')],
    ['external','项目网站',r.homepage?anchor(r.homepage,esc(r.homepage.split('/')[2])+icon('external',14),'link'):'未提供']
  ]
  return `<article class="card panel details"><div class="card-top"><h2>${icon('layers',21)}仓库信息</h2></div>
    <dl>${rows.map(([glyph,k,v])=>`<div><dt>${icon(glyph,16)}${k}</dt><dd>${v}</dd></div>`).join('')}</dl>
    ${anchor(url,icon('github',18)+'在 GitHub 查看仓库'+icon('external',15),'btn repo-btn')}</article>`
}
function explain(f) {
  const path=f.path.toLowerCase()
  const dict={'.github':'协作配置和自动化工作流','src':'项目源代码','lib':'项目库代码','crates':'Rust 模块','packages':'独立模块和子包','scripts':'构建及维护脚本','docs':'项目文档','examples':'示例代码','bin':'命令行入口','app':'应用代码','public':'静态资源','dist':'构建产物','tests':'自动化测试','test':'测试代码','assets':'静态资源','plugins':'扩展插件','components':'界面组件','cmd':'命令行程序入口','package.json':'项目依赖和运行脚本','pyproject.toml':'Python 项目配置','requirements.txt':'Python 依赖清单','tsconfig.json':'TypeScript 编译配置','cargo.toml':'Rust 项目清单','go.mod':'Go 模块和依赖','dockerfile':'容器构建说明','.gitignore':'Git 忽略规则','makefile':'构建任务','changelog.md':'版本变更记录'}
  return dict[path] || (/^readme/.test(path)?'项目说明和使用方法':/^licen[cs]e|^copying/.test(path)?'许可条款':/^contributing/.test(path)?'贡献指南':/lock/.test(path)?'依赖版本锁定文件':/^security/.test(path)?'项目安全政策':f.dir?'目录':'文件')
}
export function explorer(r,tab='tree',expanded=false) {
  const files=r.files.slice().sort((a,b)=>rank(a)-rank(b))
  function rank(f) {
    const i=Object.values(r.guide).indexOf(f.path)
    return i>=0 ? i : f.dir ? 8 : 9
  }
  const tree=tab==='tree'
  const items=tree?files.slice(0,expanded?files.length:7).map(f=>
    `<li>${icon(f.dir?'folder':'file',17)}${fileLink(r,f.path,esc(f.path))}<span>${explain(f)}</span></li>`).join(''):
    r.recent.map(c=>`<li>${icon('commit',18)}${anchor(repoUrl(r)+'/commit/'+encodeURIComponent(c.sha),esc(c.message),'link')}<span>${esc(c.author)} · ${date(c.at)}</span></li>`).join('')
  return `<div class="card-top"><h2>${icon(tree?'folder':'commit',21)}${tree?'目录导览':'最近提交'}</h2>
   <div class="segments"><button class="plain" data-tab="tree" aria-pressed="${tree}">仓库文件</button><button class="plain" data-tab="log" aria-pressed="${!tree}">提交记录</button></div></div>
   <ul class="files">${items || '<li>暂未获取到相应数据</li>'}</ul>
   ${tree && files.length>7?`<button class="text-btn expand" data-action="expand" aria-expanded="${expanded}">${expanded?'收起文件':'查看全部 '+files.length+' 项'} ${icon('down',15)}</button>`:''}`
}
export function renderReport(r,example,days) {
  const stale=previous(r)
  return top(r,example) + (stale?`<p class="takeaway">${icon('clock',16)}部分统计未更新。${esc(stale)}</p>`:'') + panel(r) + `<div class="grid">
      <article class="card panel chart" id="trend">${trend(r,days)}</article>
      <article class="card panel chart" id="lang">${languages(r)}</article>
      ${guide(r)}${details(r)}
      <article class="card panel" id="explorer">${explorer(r)}</article>
    </div>
    <p class="source">采集于 ${date(r.fetched,true)} · 提交趋势按 UTC 统计，未计入合并提交。${example?'这是内置示例，点击刷新可获取最新数据。':''}</p>`
}
