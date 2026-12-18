import {esc, fmt, icon} from './ui.js'

export const total = arr => arr.reduce((n,e)=>n+e[1],0)
export function trendSummary(report, days=30) {
  const a = report.activity
  const list = a.slice(-days)
  const count = total(list)
  const prev = a.slice(-(days*2), -days)
  const delta = prev.length === days && total(prev) ? ((count/total(prev) - 1)*100) : null
  return {list,count,delta,active:list.filter(e=>e[1]>0).length}
}
function group(list, step) {
  const points = []
  for(let end=list.length; end>0; end-=step) {
    const chunk = list.slice(Math.max(end-step,0),end)
    const start = chunk[0][0], last = chunk.at(-1)[0]
    points.unshift([start,total(chunk),last])
  }
  return points
}
function short(s) {return s.slice(5).replace('-','/')}
function niceMaximum(max) {
  const digits = 10**Math.floor(Math.log10(Math.max(max/4,1)))
  return [1,1.5,2,2.5,3,4,5,6,8,10].map(v => Math.ceil(v*digits)*4).find(x=>x>=max) || 4
}
function curve(points) {
  // Horizontal tangents at extrema keep the line inside the actual data range.
  const slope = points.map(([,y],i)=>{
    const left = y-(points[i-1]?.[1]??y), right=(points[i+1]?.[1]??y)-y
    return left*right>0 ? 2*left*right/(left+right) : 0
  })
  let d = `M${points[0].join(' ')}`
  for(let i=1;i<points.length;i++) {
    const [x0,y0]=points[i-1], [x,y]=points[i]
    d+=` C${x0+(x-x0)*.38} ${y0+slope[i-1]*.38} ${x-(x-x0)*.38} ${y-slope[i]*.38} ${x} ${y}`
  }
  return d
}
export function trend(report, days) {
  const {list, count, delta} = trendSummary(report,days)
  const step = days===30 ? 1 : days===90 ? 3 : 7
  const values = group(list,step)
  const control = `<div class="segments" role="group" aria-label="提交趋势时间范围">${[[30,'近 30 天'],[90,'近 90 天'],[364,'近一年']].map(([n,label])=>
    `<button class="plain" aria-pressed="${n===days}" data-days="${n}">${label}</button>`).join('')}</div>`
  const title = `<div class="card-top"><h2>${icon('chart',21)}提交趋势</h2>${control}</div>`
  if(!values.length) return title+'<div class="no-chart">GitHub 暂未返回提交统计</div>'
  const top = niceMaximum(Math.max(...values.map(v=>v[1])))
  const width=680, height=158
  const pts = values.map((e,i)=>[i*width/Math.max(1,values.length-1), +((1-e[1]/top)*height).toFixed(2)])
  const d = curve(pts)
  const ticks = [0,1,2,3,4].map(i=>`<div class="gridline" style="top:${i*25}%"><span>${fmt(top*(4-i)/4)}</span></div>`).join('')
  const labels = Array.from({length:Math.min(6,values.length)},(_,i)=>{
    const k = Math.round((values.length-1)*i/Math.max(1, Math.min(5,values.length-1)))
    return `<span style="left:${k*100/Math.max(values.length-1,1)}%">${short(values[k][0])}</span>`
  }).join('')
  const targets = values.map(([start,n,end],i)=>{
    const msg=`${start===end?start:short(start)+' – '+short(end)} · ${fmt(n)} 次提交`
    return `<span class="target" tabindex="${i===0?'0':'-1'}" role="img" aria-label="${msg}" data-tooltip="${msg}" style="--x:${pts[i][0]*100/width}%;--y:${pts[i][1]*100/height}%;--hit:${100/Math.max(values.length-1,1)}%"></span>`
  }).join('')
  const deltaText = delta!=null ? `<span class="change ${delta<0?'minus':''}" title="与此前 ${days} 天相比">${delta<0?'↓':delta>0?'↑':''} ${Math.abs(delta).toFixed(1)}%</span>` : ''
  return title+`<div class="chart-info">共 <strong>${fmt(count)}</strong> 次提交 ${deltaText}<span>${step===1?'按天':step===3?'每 3 天':'按周'}统计</span></div>
    <div class="graph" aria-label="提交次数，使用左右方向键查看各点">
      ${ticks}<svg class="plot" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-hidden="true">
        <defs><linearGradient id="area" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#4286ff" stop-opacity=".29"/><stop offset="1" stop-color="#4286ff" stop-opacity=".015"/></linearGradient></defs>
        <path d="${d} L${width} ${height} L0 ${height} Z" fill="url(#area)"/>
        <path d="${d}" fill="none" stroke="var(--chart)" stroke-width="2.7" vector-effect="non-scaling-stroke" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
      <div class="ticks">${labels}</div>
      <div class="targets">${targets}</div><span class="tip"></span>
    </div>`
}
const palette = ['#3778f6','#22c1a1','#ffb444','#9467ed','#f6788d','#76c9f4']
export function languages(report) {
  const rows=report.languages.slice()
  const title=`<div class="card-top"><h2>${icon('pie',21)}语言分布</h2><button class="plain icon-btn subtle" data-action="languages" aria-label="查看语言统计说明" title="查看语言统计说明">${icon('info',17)}</button></div>`
  if(!rows.length) return title+'<div class="no-chart">暂未获取到语言数据</div>'
  if(rows.length>6) rows.splice(5,Infinity,{name:'Other', percent:rows.slice(5).reduce((s,x)=>s+x.percent,0)})
  const sum=rows.reduce((s,e)=>s+e.percent,0)||100
  let offset=0
  const ring=rows.map(({name,percent},i)=>{
    const len=percent*100/sum, gap=rows.length===1?0:Math.min(.42,len*.24)
    const result=`<circle cx="100" cy="100" r="83" pathLength="100" stroke="${palette[i]}" stroke-dasharray="${len-gap} ${100-len+gap}" stroke-dashoffset="${-offset}" data-seg="${i}"><title>${esc(name)} ${percent.toFixed(1)}%</title></circle>`
    offset+=len
    return result
  }).join('')
  const list=rows.map(({name,percent},i)=>`<li tabindex="0" data-seg="${i}"><i style="background:${palette[i]}"></i><span>${esc(name==='Other'?'其他':name)}</span><b>${percent.toFixed(1)}%</b></li>`).join('')
  const hasOther=report.languages.some(x=>x.name==='Other')
  return title+`<div class="lang-body">
    <div class="donut"><svg viewBox="0 0 200 200" fill="none" stroke-width="30" role="img" aria-label="代码语言占比">${ring}</svg>
    <div class="center"><strong>${report.languages.length-(hasOther?1:0)}${hasOther?'+':''}</strong>种语言</div></div>
    <ul class="legend">${list}</ul></div>`
}
export function initCharts(container) {
  function hover(target) {
    const el=target.closest('.target')
    const tip=container.querySelector('.tip')
    if(tip) {
      tip.hidden=!el
      if(el) {
        const pct=Number.parseFloat(el.style.getPropertyValue('--x'))
        tip.textContent=el.dataset.tooltip
        tip.style.left=`clamp(84px, ${pct}%, 100% - 84px)`
        tip.style.top=`calc(${el.style.getPropertyValue('--y')} - 44px)`
      }
    }
    const seg=target.closest('[data-seg]')?.dataset.seg
    container.querySelectorAll('[data-seg]').forEach(x=>x.classList.toggle('muted',seg!==undefined && seg!==x.dataset.seg))
  }
  container.addEventListener('pointerover',e=>hover(e.target))
  container.addEventListener('focusin',e=>hover(e.target))
  container.addEventListener('pointerleave',()=>hover(container))
  container.addEventListener('focusout',()=>hover(container))
  container.addEventListener('keydown',e=>{
    if(!e.target.matches('.target') || !['ArrowLeft','ArrowRight'].includes(e.key)) return
    e.preventDefault()
    const next=e.key==='ArrowLeft'?e.target.previousElementSibling:e.target.nextElementSibling
    if(next) { e.target.tabIndex=-1; next.tabIndex=0; next.focus({preventScroll:true}) }
  })
}
