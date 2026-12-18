import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {comparisonDNA,difference,exportDNA,markdownDNA,panel,rankMatches} from '../src/static/dna.js'

const index=JSON.parse(readFileSync(new URL('../src/examples/dna_index.json',import.meta.url)))
const report=(name,...keys)=>({name,dna:keys.map(id=>({id,label:id,detail:id,proof:[{source:'README',text:id}]}))})

test('Only the selected feature qualifies. Extra capabilities affect the score. Stars do not.',()=>{
  const subject=report('org/one','A','B','C')
  const a=report('other/two','A','B','C','D')
  const b=report('other/three','A','B')
  const c=report('other/four','C')
  b.stars=200000
  const ranked=rankMatches(subject,[a,b,c],[],[])
  assert.deepEqual(ranked.map(x=>x.report.name),[a.name,b.name])
  assert.equal(ranked[0].score,.75)
  assert.equal(ranked[1].score,2/3)
  assert.deepEqual(rankMatches(subject,[a,b,c],[],[],'C').map(x=>x.report.name),[a.name,c.name])
  assert.deepEqual(rankMatches(report('empty/repo'),[a],[],[]),[])
})

test('Self, aliases, forks, archived projects and duplicates are excluded',()=>{
  const subject={...report('org/one','A'),alias:'org/previous'}
  const a=report('other/two','A','B')
  const rows=[subject,report('ORG/PREVIOUS','A'),{...report('org/new','A'),alias:'ORG/ONE'},
    {...report('org/old','A'),archived:true},{...report('org/fork','A'),fork:true},a]
  const ranked=rankMatches(subject,rows,[report('OTHER/TWO','A')],[])
  assert.equal(ranked.length,1)
  assert.equal(ranked[0].report,a)
  assert.equal(rankMatches(subject,rows,[],[a])[0].source,'本机报告')
})

test('Built-in results are usable offline and the comparison distinguishes new functions',()=>{
  const request=index.find(r=>r.name==='psf/requests')
  const [match]=rankMatches(request,index,[],[])
  assert.equal(match.report.name,'encode/httpx')
  assert.equal(match.shared.length,9)
  assert.equal(match.score,.75)
  const delta=difference(request,match.report)
  assert.deepEqual(delta.onlyFirst,[])
  assert.ok(delta.onlySecond.some(f=>f.id==='http2'))
  assert.match(comparisonDNA(request,match.report)[1][2],/HTTP\/2/)
  assert.equal(comparisonDNA(request,report('x/empty'))[0][1],'资料不足')
  assert.ok(!panel(report('x/empty')).includes('找相似项目'))
})

test('Reports escape repository text and link evidence to the original revision',()=>{
  const item=report('org/repo','<img src=x onerror="bad">')
  item.revision='a'.repeat(40)
  item.readme_path='docs/README file.md'
  for(const output of [panel(item),exportDNA(item)]) {
    assert.ok(!output.includes('<img'))
    assert.match(output,/&lt;img/)
  }
  for(const output of [exportDNA(item),markdownDNA(item,String)]) {
    assert.match(output,/项目功能 DNA/)
    assert.ok(output.includes('https://github.com/org/repo/blob/'+item.revision+'/docs/README%20file.md'))
    assert.ok(!output.includes('data-dna='))
  }
})
