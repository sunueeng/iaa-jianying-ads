// Offline model of a canvas with overlapping generation and out-of-order completions.
import assert from 'node:assert/strict'
import {readFile, mkdtemp, writeFile, readdir} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
const src=await readFile(new URL('../iaa-jianying-ads/scripts/canvas.mjs',import.meta.url),'utf8')
const AsyncFunction=Object.getPrototypeOf(async()=>{}).constructor
const invoke=new AsyncFunction('cfg','listTaskSpaces','useTaskSpace','console','setTimeout','Date',src)
const project='00000000-0000-0000-0000-000000000123'
async function mock({track='speech',limit=0,uncertain=0}={}){
  const root=await mkdtemp(join(tmpdir(),'iaa-dispatch-'))
  const nodes=[],clicks=[],events=[],downloads=[],times=[]
  const real=process.argv.includes('--real-time')
  let now=1_800_000_000_000
  const Clock=real?Date:class extends Date{static now(){return now}}
  const pacingDir=join(root,'shared')
  const timer=real?setTimeout:((fn,ms)=>{now+=ms;fn()})
  const items=Array.from({length:10},(_,i)=>{
    const id=String(i+1).padStart(2,'0')
    return {project,id,track,request:join(root,id+'.request.json'),prepared:join(root,id+'.filled.json'),
      ack:join(root,id+'.ack.json'),media:join(root,id+'.mp3'),spec:{model:'Seed Audio 1.5',mode:'全能配音',
        prompt:track+' demo '+id,speed:track==='speech'?8:0,subtitles:track==='speech'?'SRT':'关闭'}}
  })
  let current,dialog=false,options=false
  const select=n=>{current=n;for(const x of nodes)x.selected=x===n}
  const page={label:'p1',url:async()=> 'https://dn-img.vigame.cn/#canvasWorkspace?projectId='+project,
    snapshot:async()=>[
      '已保存','button @1 css:button[aria-label="添加节点"]','@2 role:menuitem[name="音频"]',
      ...nodes.map(n=>'"'+n.state+'"'),
      'textfield @3 role:textbox[name="音频台词和声音指令"]','button @4 css:button[aria-label="声音参数"]',
      dialog?'dialog "声音参数"\n "44.1 kHz" MP3\n @5 role:spinbutton[name="语速"]\n "'+current.speed+'"\n @9 role:spinbutton[name="音量"]\n "0"\n @10 role:spinbutton[name="音调"]\n "0"\n button @6 css:button[aria-label="字幕"] [collapsed] "'+current.subtitles+'"':'',
      options?'listboxoption @7 role:option[name="SRT"] [unselected]':'',
      'button @8 css:button[aria-label="生成音频"]',
      current?.player?'button @11 css:button[aria-label="下载音频"]':''].join('\n'),
    waitForSelector:async()=>{},mouse:{click:async x=>select(nodes[x])},
    fill:async(ref,v)=>{if(ref==='@3')current.text=v;else if(ref==='@5')current.speed=v;else assert.fail(ref)},
    click:async ref=>{
      if(ref==='@1')return
      if(ref==='@2'){nodes.push({id:'node_'+nodes.length,speed:0,subtitles:'关闭',state:'',text:''});select(nodes.at(-1));return}
      if(ref==='@7'){options=false;current.subtitles='SRT';return}
      assert.equal(ref,'@8')
      assert.ok(!current.state);assert.ok(!clicks.includes(current.id))
      assert.equal(current.text,items[clicks.length].spec.prompt)
      times.push(Clock.now());clicks.push(current.id)
      current.state=limit===clicks.length?'并发已达上限':uncertain===clicks.length?'':clicks.length%2?'排队中':'生成中'
    },
    evaluate:async(fn,arg)=>{
      if(fn.name==='audioNodes'){
        const dom=nodes.map(n=>({dataset:{nodeId:n.id},innerText:n.state,
          classList:{contains:()=>n.selected},querySelector:()=>n.player,
          querySelectorAll:k=>k.startsWith('button')&&n.player&&n.selected?[{getAttribute:()=>'下载音频'}]:[]}))
        return Function('document','return ('+fn.toString()+')()')({querySelectorAll:()=>dom})
      }
      if(arg==='声音参数'){dialog=!dialog;return}
      if(arg==='字幕'){options=true;return}
      if(typeof arg==='string'&&arg.startsWith('node_'))return {selected:current.id===arg,safe:true,x:nodes.findIndex(n=>n.id===arg),y:0}
      if(fn.toString().includes('links[0].click')){downloads.push(current.id);return}
      return {node:current.id,inputs:1,text:current.text,model:['Seed Audio 1.5'],mode:['全能配音']}
    },
    waitForEvent:async()=>({saveAs:async path=>writeFile(path,'audio-'+current.id),failure:async()=>null})
  }
  const call=async(action,authorized=false,more={})=>invoke({space:'offline',action,authorized,items,page:'p1',project,pacingDir,...more},
    async()=>[{name:'offline'}],async()=>({page:()=>page}),{log:x=>events.push(JSON.parse(x))},timer,Clock)
  await assert.rejects(call('dispatch'),/授权/)
  if(real){
    await call('dispatch',true,{items:items.slice(0,2)})
    assert.equal(times.length,2)
    assert.ok(times[1]-times[0]>=10_000)
    console.log('real elapsed milliseconds between simulated clicks:',times[1]-times[0])
    return
  }
  await call('dispatch',true)
  assert.equal(times[0],1_800_000_000_000)
  for(let i=1;i<times.length;i++)assert.equal(times[i]-times[i-1],10000)
  const count=limit||uncertain||10
  assert.equal(clicks.length,count)
  assert.equal(nodes.filter(n=>n.player).length,0)
  assert.equal(downloads.length,0)
  assert.equal((await readdir(root)).filter(n=>n.endsWith('.request.json')).length,count)
  if(limit||uncertain){
    assert.equal(events.at(-1).outcomes.at(-1).status,limit?'LIMIT_REACHED':'CHECK_ORIGINAL')
    assert.equal(events.at(-1).remaining.length,10-count)
    return
  }
  assert.equal(events.at(-1).outcomes.filter(x=>x.status==='SUBMITTED').length,10)
  for(const i of [2,6,9]){nodes[i].state='';nodes[i].player=true}
  for(const item of items)item.node=JSON.parse(await readFile(item.request,'utf8')).node
  const beforeCollect=now
  await call('collect')
  assert.equal(now,beforeCollect)
  assert.deepEqual(downloads,['node_2','node_6','node_9'])
  assert.equal(clicks.length,10)
  assert.equal(events.at(-1).outcomes.filter(x=>x.status==='PENDING').length,7)
  assert.equal(times[9]-times[0],90000)
  // Start a fresh invocation for a different track in a different work directory.
  const nextDir=await mkdtemp(join(tmpdir(),'iaa-single-'))
  const other=track==='speech'?'music':'speech'
  const single={track:other,id:'11',project,node:'node_next',request:join(nextDir,'11.request.json'),
    spec:{...items[0].spec,prompt:'different prompt',speed:other==='music'?0:8,subtitles:other==='music'?'关闭':'SRT'}}
  items.push(single)
  nodes.push({id:single.node,text:single.spec.prompt,speed:single.spec.speed,subtitles:single.spec.subtitles,state:''})
  select(nodes.at(-1))
  now+=3500
  await call('submit',true,single)
  assert.equal(times[10]-times[9],10000)
  assert.equal(events.filter(x=>x.status==='AUDIO_SPACING').at(-1).waitMs,6500)
  const after=now
  await writeFile(join(pacingDir,'generate.lock'),'another worker')
  await assert.rejects(call('submit',true,single),/生成锁/)
  assert.equal(clicks.length,11);assert.equal(now,after)
}
await mock()
if(!process.argv.includes('--real-time')){
await mock({track:'music'})
await mock({limit:4})
await mock({uncertain:3})
console.log('PASS 10s between clicks, 90s span, cross-track single submit, busy lock, collection, cap and ambiguous receipt')
}
