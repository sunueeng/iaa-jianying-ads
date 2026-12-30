// Loaded with a per-round cfg from workbench.py, inside ego-browser nodejs.
const fs=await import('node:fs/promises')
const home='https://dn-img.vigame.cn/'
const existing=(await listTaskSpaces()).find(x=>x.name===cfg.space)
const stop=m=>{throw Error(m)}
const check=(b,m)=>{if(!b)stop(m)}
const info=(status,extra={})=>console.log(JSON.stringify({status,...extra}))
const once=async(path,obj)=>fs.writeFile(path,JSON.stringify({...obj,at:new Date().toISOString()},null,2),{flag:'wx'})
const snap=async page=>page.snapshot({scope:'full_page'})
async function observe(page,match){
  let s=''
  for(let i=0;i<5;i++){s=await snap(page);if(match(s))break}
  return s
}
function ref(s,match){
  const lines=s.split('\n').filter(l=>match.test(l)&&/@\d+/.test(l))
  check(lines.length===1,'无法唯一定位 '+match.source+'，请按当前快照核对，不要重复生成')
  return lines[0].match(/@\d+/)[0]
}
function projectOf(raw){
  const u=new URL(raw)
  if(u.origin!==new URL(home).origin)return null
  const id=u.searchParams.get('projectId')||new URLSearchParams(u.hash.split('?')[1]||'').get('projectId')
  return /^[0-9a-f-]{36}$/i.test(id||'')?id.toLowerCase():null
}
const trusted=async p=>{check(new URL(await p.url()).origin===new URL(home).origin,'请在工作台官方页面操作')}
async function enter(p){
  const newProject=/button[^\n]*"新建项目"/
  const landing=/button @\d+ "开始设计"/
  const needsLogin=/登录工作台|飞书登录|扫码登录|请登录|重新登录|登录后继续|验证码|登录过期/
  const any=s=>newProject.test(s)||landing.test(s)||needsLogin.test(s)
  if(new URL(await p.url()).origin!==new URL(home).origin)return info('LOGIN_REQUIRED')
  let s=await observe(p,any)
  if(!any(s)&&s.includes('正在加载 Agent 首页')){
    try{await p.waitForSelector('text=正在加载 Agent 首页',{state:'hidden',timeout:8000})}catch{}
    s=await observe(p,any)
  }
  if(new URL(await p.url()).origin!==new URL(home).origin||needsLogin.test(s))return info('LOGIN_REQUIRED')
  if(landing.test(s)&&!newProject.test(s)){
    const first=s.split('\n').find(l=>landing.test(l))
    await p.click(first.match(/@\d+/)[0])
    try{await p.waitForSelector('role:button[name="新建项目"]',{timeout:5500})}catch{}
    s=await observe(p,x=>newProject.test(x)||needsLogin.test(x))
  }
  if(needsLogin.test(s)||new URL(await p.url()).origin!==new URL(home).origin)return info('LOGIN_REQUIRED')
  if(newProject.test(s)&&/个人中心|个人菜单/.test(s)&&/本人最近项目|最近项目|项目列表/.test(s))
    return info('HOME_READY',{account:'请核对本人账号',audio:'尚未验证节点权限',billing:'未生成'})
  return info('HOME_UNVERIFIED',{hasHome:s.includes('个人中心'),hasProjects:s.includes('新建项目'),loading:s.includes('加载'),next:'检查登录、权限或页面加载状态，不能视为可生成'})
}
function canvasStatus(s){
  if(/扫码登录|请登录|登录过期|登录后继续/.test(s))return 'LOGIN_REQUIRED'
  if(/项目暂时无法打开|项目不存在|权限不足|无权访问|没有权限/.test(s))return 'ACCESS_REQUIRED'
  if(!s.includes('添加节点')||/正在打开画布|正在加载画布/.test(s))return 'CANVAS_UNVERIFIED'
  return /已保存|正在保存|保存中|音频台词和声音指令|拖动播放进度/.test(s)?'CANVAS_READY':'CANVAS_UNVERIFIED'
}
// Read only the target audio node. A sibling can be generating or finished.
function audioNodes(){
  return [...document.querySelectorAll('.canvas-node.canvas-node-audio[data-node-id]')].map(n=>{
    const labels=[...n.querySelectorAll('button[aria-label]')].map(e=>e.getAttribute('aria-label'))
    const status=[...n.querySelectorAll('[role="status"],[role="alert"],[aria-live]')].map(e=>e.innerText).join(' ')
    const visible=(n.innerText||'').split('\n').map(x=>x.trim()).filter(x=>x.length<32).join('\n')
    const text=status+'\n'+visible
    const player=!!n.querySelector('[data-canvas-audio-player]')
    const failed=/生成失败|配音失败|提交失败|生成异常|已取消/.test(text)
    const limited=/并发.*上限|同时生成.*上限|请求过于频繁|额度不足|余额不足|队列已满|限流/.test(text)
    const busy=/生成中|排队中|等待中|等待生成|已提交|已受理|正在提交|正在生成|处理中/.test(text)
    return {id:n.dataset.nodeId,selected:n.classList.contains('is-selected'),player,failed,limited,busy,
      download:labels.includes('下载音频'),srt:[...n.querySelectorAll('a')].some(a=>a.innerText.trim()==='SRT 字幕')}
  })
}
async function nodeState(p,id){
  const nodes=await p.evaluate(audioNodes)
  return nodes.find(n=>n.id===id)
}
function available(n){
  return n&&n.selected&&!n.busy&&!n.player&&!n.download&&!n.failed&&!n.limited
}
function globalCheck(s){
  const state=canvasStatus(s)
  check(state==='CANVAS_READY',state+'：先核对本人原画布，勿重新生成')
  check(!/余额不足|额度不足|并发.*上限|队列已满|请求过于频繁|确认扣费|确认支付|请稍后再试/.test(s),'工作台限制或等待本人确认，请查原单')
}
// Shared by single submits, batch submits and both audio tracks. No project data here.
const generationGapMs=10_000
async function generateSpaced(p,item){
  const dir=cfg.pacingDir
  check(dir,'缺少音频间隔记录目录，请使用当前版本的 workbench.py')
  await fs.mkdir(dir,{recursive:true})
  const lock=dir+'/generate.lock', stamp=dir+'/last-click-ms'
  try{await fs.writeFile(lock,String(Date.now()),{flag:'wx'})}
  catch(e){
    if(e.code==='EEXIST')stop('已有生成操作或前次中断。请先核对原单及生成锁，勿重复提交。')
    throw e
  }
  let attempted=false
  try{
    let last
    try{
      last=Number(await fs.readFile(stamp,'utf8'))
      check(Number.isSafeInteger(last)&&last>0,'上次音频点击时间不可用，暂停提交')
    }catch(e){if(e.code!=='ENOENT')throw e}
    if(last!==undefined){
      const remaining=Math.max(0,generationGapMs-Math.max(0,Date.now()-last))
      if(remaining>0){
        info('AUDIO_SPACING',{id:item.id,track:item.track,waitMs:remaining})
        const deadline=Date.now()+remaining
        let wait=remaining
        while(wait>0){
          await new Promise(resolve=>setTimeout(resolve,wait))
          wait=deadline-Date.now()
        }
      }
    }
    // Re-observe after the delay: never click with an old ref or a changed selection.
    await selected(p,true,item)
    await parameters(p,false,item)
    const {s,data}=await selected(p,true,item)
    globalCheck(s)
    check(available(await nodeState(p,data.node)),'当前节点非可提交状态，核对原单')
    const generate=ref(s,/button.*aria-label="生成音频"/)
    check(!s.split('\n').find(l=>l.includes(generate+' '))?.includes('disabled'),'生成按钮不可用')
    await once(item.request,{project:item.project,id:item.id,track:item.track,spec:item.spec,node:data.node,stage:'intent_before_click'})
    attempted=true
    await p.click(generate)
    return data.node
  }finally{
    // Wait from click completion, even if the click threw and its outcome is unknown.
    // If saving the timestamp fails, leave the exclusive lock in place.
    if(attempted)await fs.writeFile(stamp,String(Date.now()))
    await fs.unlink(lock)
  }
}
async function batchRun(p,cfg){
  const dispatch=cfg.action==='dispatch'
  check(!dispatch||cfg.authorized===true,'缺少本轮批量授权')
  const outcomes=[]
  for(const item of cfg.items){
    check(item.project===cfg.project,'批次项目不一致')
    const {id,track}=item
    let status
    if(dispatch){
      const before=new Set((await p.evaluate(audioNodes)).map(n=>n.id))
      await act(p,{...item,action:'add',batch:true})
      const nodes=await p.evaluate(audioNodes)
      const fresh=nodes.filter(n=>n.selected&&!before.has(n.id))
      check(fresh.length===1&&available(fresh[0]),'新音频节点尚未就绪，请检查，不重复新建')
      const node=fresh[0].id
      await act(p,{...item,action:'fill',expectedNode:node})
      status=await act(p,{...item,action:'submit',node,authorized:true})
      outcomes.push({id,track,node,status})
      if(status!=='SUBMITTED')break
    }else{
      const n=await nodeState(p,item.node)
      if(!n||!n.player||n.busy||n.failed||n.limited){
        status=n?.failed?'FAILED':n?.busy?'PENDING':'CHECK_ORIGINAL'
      }else{
        try{status=await act(p,{...item,action:'download'})}
        catch(err){
          if(!/原节点未在视口内/.test(String(err)))throw err
          status='LOCATE_ORIGINAL'
        }
      }
      outcomes.push({id,track,node:item.node,status})
    }
  }
  info(dispatch?'DISPATCH_RESULT':'COLLECT_RESULT',{outcomes,remaining:cfg.items.slice(outcomes.length).map(x=>x.id)})
}
async function inspect(p){
  if(new URL(await p.url()).origin!==new URL(home).origin)return info('LOGIN_REQUIRED')
  try{await p.waitForSelector('button[aria-label="添加节点"]',{timeout:7000})}catch{}
  const s=await observe(p,x=>canvasStatus(x)!=='CANVAS_UNVERIFIED')
  if(new URL(await p.url()).origin!==new URL(home).origin||/扫码登录|请登录|登录过期/.test(s))return info('LOGIN_REQUIRED')
  const id=projectOf(await p.url())
  if(cfg.project)check(id===cfg.project,'画布不匹配')
  const nodes=await p.evaluate(audioNodes)
  const hasModel=s.includes('Seed Audio 1.5')&&s.includes('全能配音')
  info(id?canvasStatus(s):'CANVAS_UNVERIFIED',
    {project:id,page:p.label,nodes,seedControls:hasModel,generateButton:s.includes('生成音频'),download:s.includes('下载音频'),
    saved:s.includes('已保存'),running:s.includes('"生成中"'),failed:/生成失败|余额不足|配音失败/.test(s),
    duration:(s.match(/"\d\d:\d\d"/g)||[]).slice(-6),audioNodes:s.split('\n').filter(l=>l.trim()==='"音频"').length})
}
async function selected(p,checkText,cfg){
  await trusted(p)
  check(projectOf(await p.url())===cfg.project,'不是指定画布，停止')
  const s=await snap(p)
  check(!/登录过期|无权访问|权限不足|余额不足/.test(s),'需要本人恢复权限或余额')
  const data=await p.evaluate(()=>{
    const el=[...document.querySelectorAll('[aria-label="音频台词和声音指令"]')].filter(n=>n.getClientRects().length)
    const label=k=>[...document.querySelectorAll('button[aria-label="'+k+'"]')].filter(n=>n.getClientRects().length).map(n=>n.innerText.trim())
    return {node:el[0]?.closest('.canvas-node[data-node-id]')?.dataset.nodeId,inputs:el.length,text:el[0]?.innerText||'',model:label('音频生成模型'),mode:label('音频生成模式')}
  })
  check(data.inputs===1&&data.model.length===1&&data.mode.length===1&&data.model[0]===cfg.spec.model&&data.mode[0]===cfg.spec.mode,'请选择唯一目标音频节点，核对 Seed Audio 1.5 / 全能配音')
  check(data.node&&(!cfg.node||cfg.node===data.node),'节点不匹配，按原节点标识恢复')
  if(checkText)check(data.text.trim().replaceAll('\r','')===cfg.spec.prompt,'当前节点内容与该稿该轨不匹配，停止')
  return {s,data}
}
async function panel(p,label){
  await p.evaluate(label=>{
    const n=document.querySelectorAll('.canvas-node.is-selected[data-node-id]')
    if(n.length!==1)throw Error('选择唯一节点')
    const targets=[...n[0].querySelectorAll('button[aria-label]')].filter(e=>e.getAttribute('aria-label')===label&&e.getClientRects().length)
    if(targets.length!==1||targets[0].disabled)throw Error('参数入口不可用')
    targets[0].click()
  },label)
}
async function parameters(p,set,cfg){
  const s=await snap(p)
  if(!s.includes('dialog "声音参数"'))await panel(p,'声音参数')
  const block=async()=> (await snap(p)).split('dialog "声音参数"').pop().split('aria-label="生成音频"')[0]
  let b=await block()
  check(b.includes('44.1 kHz')&&b.includes('MP3'),'请在声音参数中设置 MP3 和 44.1 kHz')
  const speed=ref(b,/role:spinbutton\[name="语速"\]/)
  if(set)await p.fill(speed,String(cfg.spec.speed))
  const subtitle=cfg.spec.subtitles
  if(set&&!b.includes('] "'+subtitle+'"')){
    await panel(p,'字幕')
    await p.click(ref(await block(),new RegExp('role:option\\[name="'+subtitle+'"\\]')))
  }
  b=await block()
  const val=key=>b.match(new RegExp('name="'+key+'"[^\\n]*\\n\\s*"(-?\\d+)"'))?.[1]
  check(val('语速')===String(cfg.spec.speed)&&val('音量')==='0'&&val('音调')==='0'&&b.includes('] "'+subtitle+'"'),'声音参数与备稿不符，暂停')
  await panel(p,'声音参数')
}
async function main(){
  const action=cfg.action
  if(!existing&&action!=='connect')stop('任务空间已关闭，请 connect 后以 open 回到原画布')
  if(existing?.ownership==='agentDelegatedToUser'&&action!=='resume')stop('当前用户接管中，等待用户完成登录')
  const task=!existing?await createTaskSpace(cfg.space):
    action==='resume'&&existing.ownership==='agentDelegatedToUser'?await takeOverTaskSpace(cfg.space):await useTaskSpace(cfg.space)
  if(action==='finish'){await task.finish({keep:[]});return info('FINISHED')}
  if(action==='handoff'){await task.handOff();return info('USER_LOGIN')}
  const p=task.page(cfg.page)
  if(action==='connect'||action==='resume'){
    if(!existing||await p.url()==='about:blank')await p.goto(home)
    if(projectOf(await p.url()))return inspect(p)
    return enter(p)
  }
  if(action==='open'){
    await p.goto(home+'#canvasWorkspace?projectId='+cfg.project)
    return inspect(p)
  }
  if(action==='inspect')return inspect(p)
  await trusted(p)
  if(action==='new'){
    const s=await snap(p)
    const btn=ref(s,/button[^\n]*"新建项目"/)
    await once(cfg.newRecord,{name:cfg.name})
    const result=await p.click(btn)
    const created=task.page(result.popups?.[0]?.label||cfg.page)
    try{await created.waitForSelector('button[aria-label="添加节点"]',{timeout:10000})}catch{}
    const view=await observe(created,x=>x.includes('双击更改画布命名'))
    const project=projectOf(await created.url())
    check(canvasStatus(view)!=='ACCESS_REQUIRED'&&project&&view.includes('未命名画布')&&view.includes('节点 0'),'请核实新建项目，勿重复创建')
    await once(cfg.newRecord+'.id',{project,page:created.label})
    info('PROJECT_CREATED',{project,page:created.label})
    await created.dblclick(ref(view,/双击更改画布命名/))
    const name=ref(await snap(created),/input\[aria-label="画布命名"\]/)
    await created.fill(name,cfg.name);await created.press(name,'Enter')
    return inspect(created)
  }
  check(projectOf(await p.url())===cfg.project,'指定画布与当前画布不一致')
  if(action==='dispatch'||action==='collect')return batchRun(p,cfg)
  return act(p,cfg)
}
async function act(p,cfg){
  const action=cfg.action
  await trusted(p)
  check(projectOf(await p.url())===cfg.project,'画布已切换')
  const view=await snap(p)
  if(['add','fill','submit'].includes(action))globalCheck(view)
  else check(canvasStatus(view)==='CANVAS_READY',canvasStatus(view)+'：请核查原画布')
  if(action==='subtitles'){
    const link=await p.evaluate(id=>{
      const node=[...document.querySelectorAll('.canvas-node[data-node-id]')].find(n=>n.dataset.nodeId===id)
      return node&&[...node.querySelectorAll('a')].find(a=>a.innerText.trim()==='SRT 字幕')?.href
    },cfg.node)
    if(!link)return info('SRT_UNAVAILABLE',{id:cfg.id})
    const url=new URL(link)
    check(url.origin===new URL(home).origin&&url.pathname.endsWith('/subtitles/srt'),'字幕不是原工作台下载链接')
    const partial=cfg.srt+'.part-'+Date.now()
    const response=await p.fetch(url.href,{saveAs:partial})
    check(response.status===200,'原字幕下载未完成，勿重新生成')
    const data=await fs.readFile(partial,'utf8')
    check(data.includes(' --> ')&&!/<html/i.test(data),'字幕格式异常')
    await fs.copyFile(partial,cfg.srt,1)
    await fs.unlink(partial)
    return info('SRT_SAVED',{id:cfg.id})
  }
  if(action==='add'){
    const s=await snap(p)
    globalCheck(s)
    await p.click(ref(s,/button.*aria-label="添加节点"/))
    await p.click(ref(await snap(p),/role:menuitem\[name="音频"\]/))
    if(cfg.batch){
      try{await p.waitForSelector('.canvas-node.is-selected [aria-label="音频台词和声音指令"]',{timeout:4000})}catch{}
      return
    }
    return inspect(p)
  }
  if(action==='fill'){
    const {s,data}=await selected(p,false,cfg)
    check(!data.text.trim()||data.text.trim()===cfg.spec.prompt,'节点已有其他内容，禁止覆盖')
    check(!cfg.expectedNode||data.node===cfg.expectedNode,'选中节点变化')
    check(available(await nodeState(p,data.node)),'仅在新建的空音频节点填稿')
    if(!data.text.trim())await p.fill(ref(s,/role:textbox\[name="音频台词和声音指令"\]/),cfg.spec.prompt)
    await parameters(p,true,cfg)
    const confirmed=await selected(p,true,cfg)
    check(confirmed.data.node===data.node,'编辑期间切换了节点')
    const binding={id:cfg.id,track:cfg.track,project:cfg.project,node:data.node,spec:cfg.spec}
    if(cfg.node)check(cfg.node===data.node,'已在不同节点备稿')
    else await once(cfg.prepared,binding)
    return info('FILLED_NOT_SUBMITTED',{id:cfg.id,track:cfg.track,node:data.node})
  }
  if(action==='submit'){
    check(cfg.authorized===true&&cfg.node,'请先核对填稿和本轮授权')
    const node=await generateSpaced(p,cfg)
    // Only wait briefly for acceptance of THIS click. Never poll for completion here.
    let n
    for(let attempt=0;attempt<6;attempt++){
      n=await nodeState(p,node)
      if(n&&(n.busy||n.player||n.failed||n.limited))break
      if(attempt<5)await new Promise(resolve=>setTimeout(resolve,140))
    }
    const status=n?.limited?'LIMIT_REACHED':n?.failed?'FAILED':n&&(n.busy||n.player)?'SUBMITTED':'CHECK_ORIGINAL'
    if(cfg.ack)await once(cfg.ack,{project:cfg.project,id:cfg.id,track:cfg.track,node,status})
    info(status,{id:cfg.id,track:cfg.track,node,paidOutcome:'unverified',retry:false})
    return status
  }
  if(action==='download'||action==='recover'){
    const state=await p.evaluate(id=>{
      const n=[...document.querySelectorAll('.canvas-node.canvas-node-audio[data-node-id]')].find(n=>n.dataset.nodeId===id)
      if(!n)return null
      const r=n.getBoundingClientRect()
      const x=r.x+Math.min(20,r.width*.1),y=r.y+Math.min(14,r.height*.14)
      return {selected:n.classList.contains('is-selected'),x,y,safe:document.elementFromPoint(x,y)?.closest('.canvas-node')===n}
    },cfg.node)
    check(state,'未找到原节点，请核对工作台原画布')
    if(!state.selected){
      check(state.safe,'原节点未在视口内，先定位原节点')
      await p.mouse.click(state.x,state.y,{label:'选择原音频节点'})
    }
    const {s}=await selected(p,true,cfg)
    if(!(await nodeState(p,cfg.node))?.download){info('NOT_READY',{retryGeneration:false});return 'NOT_READY'}
    ref(s,/button.*aria-label="下载音频"/)
    if(action==='recover')await once(cfg.request,{project:cfg.project,id:cfg.id,track:cfg.track,spec:cfg.spec,node:cfg.node,stage:'recovered_existing_node'})
    const dl=p.waitForEvent('download',{timeout:30000})
    await p.evaluate(()=>{
      const links=[...document.querySelectorAll('button[aria-label="下载音频"]')].filter(n=>n.getClientRects().length)
      if(links.length!==1||links[0].disabled)throw Error('请选中唯一已完成节点')
      links[0].click()
    })
    const item=await dl
    const partial=cfg.media+'.part-'+Date.now()
    await item.saveAs(partial)
    check(!(await item.failure()),'下载未完成，从原单重取')
    await fs.copyFile(partial,cfg.media,1)
    await fs.unlink(partial)
    const subtitle=cfg.track==='speech'&&s.includes('SRT 字幕')
    info('SAVED',{id:cfg.id,track:cfg.track,subtitle})
    return 'SAVED'
  }
}
await main()
