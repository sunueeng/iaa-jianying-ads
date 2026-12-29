// Local UI fixtures with no network, no live browser, no generation.
import assert from 'node:assert/strict'
import {readFile,mkdtemp} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
const script=await readFile(new URL('../iaa-jianying-ads/scripts/canvas.mjs',import.meta.url),'utf8')
const AsyncFunction=Object.getPrototypeOf(async()=>{}).constructor
const invoke=new AsyncFunction('cfg','listTaskSpaces','useTaskSpace','console',script)
const dir=await mkdtemp(join(tmpdir(),'iaa-test-'))
const project='00000000-0000-0000-0000-000000000123'
const cfg={space:'demo',project,page:'p1',node:'demo',srt:join(dir,'01.srt'),id:'01'}
let txt='添加节点',clicks=0,status='',href
const page={
  snapshot:async()=>txt, url:async()=> 'https://dn-img.vigame.cn/#canvasWorkspace?projectId='+project,
  waitForSelector:async()=>{}, click:async()=>{clicks++},
  evaluate:async(_,id)=>id?href:[],
  fetch:async(url,opt)=>{assert.equal(url,href);const fs=await import('node:fs/promises');await fs.writeFile(opt.saveAs,'1\n00:00:00,000 --> 00:00:01,000\n测试');return {status:200}}
}
const run=async action=>{await invoke({...cfg,action},async()=>[{name:'demo'}],async()=>({page:()=>page}),{log:l=>status=JSON.parse(l).status});return status}
assert.equal(await run('inspect'),'CANVAS_UNVERIFIED')
txt+=' 已保存 项目不存在或当前账号无权访问'
assert.equal(await run('inspect'),'ACCESS_REQUIRED')
for(const action of ['add','fill','submit','download','subtitles'])await assert.rejects(run(action),/ACCESS_REQUIRED/)
txt='添加节点 已保存'
assert.equal(await run('inspect'),'CANVAS_READY')
assert.equal(await run('subtitles'),'SRT_UNAVAILABLE')
href='https://example.org/subtitles/srt'
await assert.rejects(run('subtitles'),/字幕不是/)
href='https://dn-img.vigame.cn/example/subtitles/srt'
assert.equal(await run('subtitles'),'SRT_SAVED')
assert.equal(clicks,0)
console.log('PASS loading state, denied project, no submit, missing subtitle, origin check, SRT save')
