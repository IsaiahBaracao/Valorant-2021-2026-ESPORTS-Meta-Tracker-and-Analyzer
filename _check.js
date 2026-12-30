const cfg={};
const canvas=document.getElementById('board'),ctx=canvas.getContext('2d');
const viewport=document.getElementById('viewport'),stage=document.getElementById('stage');
const agentSelect=document.getElementById('agentSelect'),sideSelect=document.getElementById('sideSelect'),abilitySelect=document.getElementById('abilitySelect');
(cfg.agentOptions||[]).forEach(n=>{let o=document.createElement('option');o.value=n;o.textContent='♟ '+n;agentSelect.appendChild(o)});
let cfgAgent=cfg.agentName, zoom=1, view='Attack';
// Set default spawn edges: attacker at bottom, defender at top for intuitive POV switching
const attackerSpawnEdge=document.getElementById('attackerSpawnEdge'),defenderSpawnEdge=document.getElementById('defenderSpawnEdge');
attackerSpawnEdge.value='bottom';
defenderSpawnEdge.value='top';
const abilityIconPreview=document.getElementById('abilityIconPreview'),abilityIconImages={};Object.values(cfg.abilityIcons||{}).forEach(group=>Object.values(group||{}).forEach(url=>{if(typeof url==='string'&&url.startsWith('http')&&!abilityIconImages[url]){let im=new Image();im.onload=()=>{updateAbilityPreview();draw()};im.src=url;abilityIconImages[url]=im}}));
function selectedAbilityIcon(){return (cfg.abilityIcons?.[cfgAgent]||{})[abilitySelect.value]||''}
function updateAbilityPreview(){let url=selectedAbilityIcon(),im=abilityIconImages[url];abilityIconPreview.innerHTML='';if(im&&im.complete&&im.naturalWidth){let el=document.createElement('img');el.src=url;el.style='width:28px;height:28px;object-fit:contain';abilityIconPreview.appendChild(el)}else abilityIconPreview.textContent=abilityGlyph(abilitySelect.value)}
function abilitiesFor(){let a=cfg.agentAbilities[cfgAgent]||['Utility marker'];abilitySelect.innerHTML='';a.forEach(n=>{let o=document.createElement('option');o.value=n;o.textContent='✦ '+n;abilitySelect.appendChild(o)});updateAbilityPreview()}
abilitySelect.addEventListener('change',updateAbilityPreview);
agentSelect.addEventListener('change',()=>{cfgAgent=agentSelect.value;abilitiesFor()});abilitiesFor();
document.getElementById('viewSelect').addEventListener('change',e=>{view=e.target.value;applyRotation();draw()});
function applyRotation(){const a=view==='Defense'?Math.PI:0;canvas.style.transform=`rotate(${a}rad)`}
function orientationKey(){return key+'_spawn_edges'}
function edgeRotation(edge){return ({left:-Math.PI/2,right:Math.PI/2,top:Math.PI,bottom:0})[edge]??0}
function currentRotation(){return edgeRotation(view==='Attack'?attackerSpawnEdge.value:defenderSpawnEdge.value)}
function saveSpawnEdges(){try{localStorage.setItem(orientationKey(),JSON.stringify({attacker:attackerSpawnEdge.value,defender:defenderSpawnEdge.value}))}catch(e){}}
try{const savedEdges=JSON.parse(localStorage.getItem(orientationKey())||'null');if(savedEdges){if(['left','right','top','bottom'].includes(savedEdges.attacker))attackerSpawnEdge.value=savedEdges.attacker;if(['left','right','top','bottom'].includes(savedEdges.defender))defenderSpawnEdge.value=savedEdges.defender}}catch(e){}
attackerSpawnEdge.addEventListener('change',()=>{saveSpawnEdges();draw()});defenderSpawnEdge.addEventListener('change',()=>{saveSpawnEdges();draw()});
const images={};Object.entries(cfg.agentImages||{}).forEach(([name,url])=>{let im=new Image();im.crossOrigin='anonymous';im.onload=draw;im.src=url;images[name.toLowerCase()]=im});
const key='valorant_strategy_'+cfg.mapName.toLowerCase().replace(/[^a-z0-9]+/g,'_');
const mapImg=new Image();let mapReady=false;if(cfg.mapImage){mapImg.onload=()=>{mapReady=true;draw()};mapImg.src=cfg.mapImage}
let tool='select',agents=[],abilities=[],walls=[],arrows=[],strokes=[],pending=null,drag=null,undoStack=[],selected=null,anim=0;
function snap(){undoStack.push(JSON.stringify({agents,abilities,walls,arrows,strokes}));if(undoStack.length>50)undoStack.shift()}
function restore(){if(!undoStack.length)return;let d=JSON.parse(undoStack.pop());({agents,abilities,walls,arrows,strokes}=d);draw()}
function setTool(t){tool=t;pending=null;document.querySelectorAll('[data-tool]').forEach(b=>b.classList.toggle('active',b.dataset.tool===t));let tips={select:'Drag agents and utility markers. Select an agent, then rotate its vision cone.',agent:'Click to place the selected agent portrait.',ability:'Choose an ability, then click to place its visual marker. Smoke abilities appear as team-coloured cloud zones.',wall:'Click two points to place a wall; vision cones stop at these walls.',arrow:'Drag to draw a directional arrow.',draw:'Drag to sketch freely on the map.'};document.getElementById('hint').textContent=tips[t]||'';draw()}
document.querySelectorAll('[data-tool]').forEach(b=>b.addEventListener('click',()=>setTool(b.dataset.tool)));
function fit(){let a=Math.abs(currentRotation()),quarter=Math.abs(a-Math.PI/2)<.001||Math.abs(a-3*Math.PI/2)<.001;let maxW=quarter?720:960,maxH=quarter?960:720;if(mapReady){let s=Math.min(maxW/mapImg.width,maxH/mapImg.height);let w=mapImg.width*s,h=mapImg.height*s;return{x:(1000-w)/2,y:(760-h)/2,w,h}}return{x:(1000-maxW)/2,y:(760-maxH)/2,w:maxW,h:maxH}}
function point(e){let r=canvas.getBoundingClientRect(),sx=(e.clientX-r.left)*1000/r.width,sy=(e.clientY-r.top)*760/r.height,a=-currentRotation(),dx=sx-500,dy=sy-380,c=Math.cos(a),sn=Math.sin(a);return{x:500+dx*c-dy*sn,y:380+dx*sn+dy*c}}
function inside(p){let r=fit();return p.x>=r.x&&p.x<=r.x+r.w&&p.y>=r.y&&p.y<=r.y+r.h}
function dist(a,b){return Math.hypot(a.x-b.x,a.y-b.y)}
function hit(p){for(let i=agents.length-1;i>=0;i--)if(dist(p,agents[i])<24)return{type:'agent',i};for(let i=abilities.length-1;i>=0;i--)if(dist(p,abilities[i])<20)return{type:'ability',i};return null}
function cross(a,b,c,d){let den=(b.x-a.x)*(d.y-c.y)-(b.y-a.y)*(d.x-c.x);if(Math.abs(den)<.0001)return null;let t=((c.x-a.x)*(d.y-c.y)-(c.y-a.y)*(d.x-c.x))/den;let u=((c.x-a.x)*(b.y-a.y)-(c.y-a.y)*(b.x-a.x))/den;if(t>0&&t<=1&&u>=0&&u<=1)return{x:a.x+t*(b.x-a.x),y:a.y+t*(b.y-a.y),t};return null}
function rayHit(a,b){let best=null;walls.forEach(w=>{let h=cross(a,b,w.a,w.b);if(!h)return;let d1=dist(a,h),d2=dist(b,h);if(d1>80||d2>80)return;if(h.t>0&&h.t<1&&h.u>=0&&h.u<=1){if(!best||h.t<best.t){best=h}}return best});}

// Wall tracing: sample map image pixels to detect occluding terrain
// Returns true if the segment from 'a' to 'b' passes through a non-floor pixel of the map
function rayTouchesMapWall(a,b){if(!mapReady||!cfg.mapImage)return false;let r=fit();let sx=a.x-500, sy=a.y-380, ex=b.x-500, ey=b.y-380;let w=r.w/h*mapImg.width|0, h=mapImg.height|0;let step=Math.max(1, Math.floor(Math.hypot(ex-sx,ey-sy)/50));for(let i=0;i<=step;i++){let t=i/step;let px=sx+(ex-sx)*t,py=sy+(ey-sy)*t;let cx=Math.floor((px+500)/2*mapImg.width/1000*w)|0,cy=Math.floor((py+380)/2*mapImg.height/760*h)|0;if(cx>=0&&cx<w&&cy>=0&&cy<h){let idx=(cy*w+cx)*4;let d=mapImg.data[idx];if(d<128)return true}// Also check a few offset points for robustnessfor(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++){let cx2=Math.max(0,Math.min(w-1,cx+dx)),cy2=Math.max(0,Math.min(h-1,cy+dy));let idx2=(cy2*w+cx2)*4;let d2=mapImg.data[idx2];if(d2<128)return true}}return false;}
'.rgba(85,168,255,.35)';// Smaller cone angle, respects view rotation
const viewAngle = view==='Defense'?Math.PI:0;
let start=a.angle-viewAngle-Math.PI/8,end=a.angle-viewAngle+Math.PI/8;
ctx.beginPath();
ctx.moveTo(a.x,a.y);
let first=true;
for(let i=0;i<=24;i++){
    let ang=start+(end-start)*i/24;
    let far={x:a.x+Math.cos(ang)*800,y:a.y+Math.sin(ang)*800};
    let h=rayHit(a,far),p=h||far;
    // Wall tracing: stop cone at map walls if ray hit something closer than far endpoint
    if(h&&rayTouchesMapWall(a,p)){
        let intersect=h;
        let dA=dist(a,intersect),dP=dist(a,p);
        p=intersect.d<dP?intersect:p
    }
    if(first){ctx.lineTo(p.x,p.y);first=false}else ctx.lineTo(p.x,p.y)
}
ctx.closePath();
ctx.fillStyle=color;
ctx.fill();
ctx.strokeStyle=edge;
ctx.lineWidth=1;
ctx.stroke()}
function drawAgent(a){let im=images[(a.name||'').toLowerCase()];ctx.save();ctx.beginPath();ctx.arc(a.x,a.y,19,0,Math.PI*2);ctx.clip();if(im&&im.complete&&im.naturalWidth)ctx.drawImage(im,a.x-19,a.y-19,38,38);else{ctx.fillStyle='#263448';ctx.fillRect(a.x-19,a.y-19,38,38);ctx.fillStyle='#fff';ctx.font='bold 12px Arial';ctx.textAlign='center';ctx.fillText(a.name.slice(0,3).toUpperCase(),a.x,a.y+4)}ctx.restore();ctx.beginPath();ctx.arc(a.x,a.y,19,0,Math.PI*2);ctx.strokeStyle=a.side==='Attack'?'#ff4655':'#55a8ff';ctx.lineWidth=3;ctx.stroke();ctx.fillStyle='#fff';ctx.font='bold 12px Arial';ctx.textAlign='center';ctx.fillText(a.name,a.x,a.y+34)}
function abilityGlyph(name){let n=(name||'').toLowerCase();if(/smoke|cloud|dark cover|nebula|veil|screen/.test(n))return '☁';if(/flash|blind|dizzy|reveal|recon|haunt|spycam/.test(n))return '◉';if(/wall|barrier|orbital|molly|incendiary|fire|snake bite|aftershock/.test(n))return '▰';if(/dash|teleport|gatecrash|satchel|updraft/.test(n))return '➤';if(/heal|resurrect|revive/.test(n))return '✚';return '✦'}
function drawSmoke(a){
 let attack=a.side==='Attack',main=attack?'rgba(255,70,85,.34)':'rgba(65,155,255,.34)',edge=attack?'rgba(255,70,85,.95)':'rgba(65,155,255,.95)',streak=attack?'rgba(255,70,85,.82)':'rgba(65,155,255,.82)';
 let pulse=1+Math.sin(anim/13+a.phase)*.035,rx=43*pulse,ry=32*pulse;
 ctx.save();ctx.translate(a.x,a.y);ctx.scale(1,0.88);
 // Soft cloud body built from overlapping translucent lobes.
 ctx.fillStyle=main;ctx.strokeStyle=edge;ctx.lineWidth=2.2;ctx.beginPath();
 [[-22,4,22],[-9,-12,23],[13,-11,22],[25,5,19],[3,12,27],[-27,-7,16]].forEach(([x,y,r])=>{ctx.moveTo(x+r,y);ctx.arc(x,y,r,0,Math.PI*2)});ctx.fill();ctx.stroke();
 // Team-coloured streaks make smoke ownership obvious at a glance.
 ctx.strokeStyle=streak;ctx.lineWidth=3;ctx.lineCap='round';
 for(let i=0;i<4;i++){let y=-19+i*12,shift=Math.sin(anim/17+a.phase+i)*5;ctx.beginPath();ctx.moveTo(-29+shift,y+5);ctx.bezierCurveTo(-14+shift,y-7,8+shift,y+10,29+shift,y-3);ctx.stroke()}
 ctx.restore();
}
function drawAbility(a){let smoke=/smoke|cloud|dark cover|nebula|veil|screen/.test((a.ability||'').toLowerCase());if(smoke){drawSmoke(a);ctx.fillStyle='#fff';ctx.font='bold 12px Arial';ctx.textAlign='center';ctx.fillText(a.agent+' · '+a.ability,a.x,a.y+52);return}
 let pulse=3+Math.sin(anim/5+a.phase)*4,attack=a.side==='Attack',color=attack?'#ff4655':'#55a8ff';ctx.strokeStyle=attack?'rgba(255,70,85,.7)':'rgba(85,168,255,.7)';ctx.lineWidth=2;ctx.beginPath();ctx.arc(a.x,a.y,15+pulse,0,Math.PI*2);ctx.stroke();ctx.fillStyle=color;ctx.beginPath();ctx.arc(a.x,a.y,14,0,Math.PI*2);ctx.fill();let iconUrl=(cfg.abilityIcons?.[a.agent]||{})[a.ability],icon=abilityIconImages[iconUrl];if(icon&&icon.complete&&icon.naturalWidth)ctx.drawImage(icon,a.x-10,a.y-10,20,20);else{ctx.fillStyle='#fff';ctx.font='bold 16px Arial';ctx.textAlign='center';ctx.fillText(abilityGlyph(a.ability),a.x,a.y+5)}ctx.font='11px Arial';ctx.fillText(a.agent+' · '+a.ability,a.x,a.y+31)}
function draw(){
 ctx.clearRect(0,0,1000,760);ctx.fillStyle='#111923';ctx.fillRect(0,0,1000,760);
 // Rotate the complete tactical board so the selected team's spawn edge is at the bottom and its approach faces upward.
 ctx.save();ctx.translate(500,380);ctx.rotate(currentRotation());ctx.translate(-500,-380);
 let r=fit();if(mapReady)ctx.drawImage(mapImg,r.x,r.y,r.w,r.h);else{ctx.fillStyle='#202b39';ctx.fillRect(r.x,r.y,r.w,r.h);ctx.strokeStyle='#39485b';for(let x=r.x;x<r.x+r.w;x+=48){ctx.beginPath();ctx.moveTo(x,r.y);ctx.lineTo(x,r.y+r.h);ctx.stroke()}for(let y=r.y;y<r.y+r.h;y+=48){ctx.beginPath();ctx.moveTo(r.x,y);ctx.lineTo(r.x+r.w,y);ctx.stroke()}ctx.fillStyle='#d5dce7';ctx.font='bold 24px Arial';ctx.textAlign='center';ctx.fillText(cfg.mapName+' · map image unavailable',500,370)}
 agents.forEach(cone);
 walls.forEach(w=>{ctx.strokeStyle='#f6c66b';ctx.lineWidth=9;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(w.a.x,w.a.y);ctx.lineTo(w.b.x,w.b.y);ctx.stroke();ctx.strokeStyle='#4c3820';ctx.lineWidth=2;ctx.stroke()});
 arrows.forEach(a=>{ctx.strokeStyle='#f4f6fa';ctx.fillStyle='#f4f6fa';ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(a.a.x,a.a.y);ctx.lineTo(a.b.x,a.b.y);ctx.stroke();let ang=Math.atan2(a.b.y-a.a.y,a.b.x-a.a.x);ctx.beginPath();ctx.moveTo(a.b.x,a.b.y);ctx.lineTo(a.b.x-16*Math.cos(ang-.45),a.b.y-16*Math.sin(ang-.45));ctx.lineTo(a.b.x-16*Math.cos(ang+.45),a.b.y-16*Math.sin(ang+.45));ctx.closePath();ctx.fill()});
 strokes.forEach(s=>{ctx.strokeStyle=s.color;ctx.lineWidth=4;ctx.lineCap='round';ctx.beginPath();s.points.forEach((p,i)=>i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y));ctx.stroke()});
 abilities.forEach(drawAbility);agents.forEach(drawAgent);if(pending){ctx.fillStyle='#ffcf70';ctx.beginPath();ctx.arc(pending.x,pending.y,5,0,Math.PI*2);ctx.fill()}
 ctx.restore();
 ctx.fillStyle=view==='Attack'?'rgba(255,70,85,.13)':'rgba(85,168,255,.13)';ctx.fillRect(0,0,1000,30);ctx.fillStyle='#fff';ctx.font='bold 13px Arial';ctx.textAlign='left';ctx.fillText(view==='Attack'?'⚔ ATTACKER POV · SPAWN AT BOTTOM':'🛡 DEFENDER POV · SPAWN AT BOTTOM',18,20);
 try{localStorage.setItem(key,JSON.stringify({agents,abilities,walls,arrows,strokes}))}catch(e){}
}
try{let s=JSON.parse(localStorage.getItem(key)||'null');if(s){agents=s.agents||[];abilities=s.abilities||[];walls=s.walls||[];arrows=s.arrows||[];strokes=s.strokes||[]}}catch(e){}
canvas.addEventListener('pointerdown',e=>{let p=point(e);if(!inside(p))return;
if(tool==='select'){let h=hit(p);if(h){selected=h.type==='agent'?agents[h.i]:null;drag={...h};snap();canvas.setPointerCapture(e.pointerId)}return}
if(tool==='agent'){snap();// Initialize angle based on view: Attack starts pointing "up" (toward map top), Defense starts pointing " down"const initialAngle = view==='Attack'?-Math.PI/2:Math.PI/2;agents.push({name:cfgAgent,side:sideSelect.value,x:p.x,y:p.y,angle:initialAngle});selected=agents[agents.length-1];draw();return}
if(tool==='ability'){snap();abilities.push({agent:cfgAgent,ability:abilitySelect.value,side:sideSelect.value,x:p.x,y:p.y,phase:Math.random()*6});draw();return}
if(tool==='wall'){if(!pending){pending=p;draw()}else{snap();walls.push({a:pending,b:p});pending=null;draw()}return}
if(tool==='arrow'){pending=p;drag={type:'arrow',start:p};canvas.setPointerCapture(e.pointerId);return}
if(tool==='draw'){snap();strokes.push({color:sideSelect.value==='Attack'?'#ff6975':'#6ebaff',points:[p]});drag={type:'draw',i:strokes.length-1};canvas.setPointerCapture(e.pointerId);return}});
canvas.addEventListener('pointermove',e=>{let p=point(e);if(!drag)return;if(drag.type==='agent'||drag.type==='ability'){let a=(drag.type==='agent'?agents:abilities)[drag.i];a.x=p.x;a.y=p.y;draw()}else if(drag.type==='arrow'){draw();ctx.strokeStyle='#fff';ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(drag.start.x,drag.start.y);ctx.lineTo(p.x,p.y);ctx.stroke()}else if(drag.type==='draw'){strokes[drag.i].points.push(p);draw()}});
canvas.addEventListener('pointerup',e=>{if(drag&&drag.type==='arrow'){let p=point(e);snap();arrows.push({a:drag.start,b:p});draw()}drag=null});
document.getElementById('rotateAgent').onclick=()=>{if(selected){selected.angle=(selected.angle||0)+Math.PI/12;draw()}else document.getElementById('hint').textContent='Select an agent marker first, then rotate its cone.'};
document.getElementById('undo').onclick=restore;document.getElementById('clear').onclick=()=>{snap();agents=[];abilities=[];walls=[];arrows=[];strokes=[];selected=null;draw()};
function setZoom(v){zoom=Math.max(.65,Math.min(2.2,v));canvas.style.width=(100*zoom)+'%';canvas.style.maxWidth='none';stage.style.width=(100*zoom)+'%';document.getElementById('hint').textContent='Zoom '+Math.round(zoom*100)+'% · scroll the map area to pan.'}
document.getElementById('zoomIn').onclick=()=>setZoom(zoom+.15);document.getElementById('zoomOut').onclick=()=>setZoom(zoom-.15);document.getElementById('resetZoom').onclick=()=>{setZoom(1);viewport.scrollTo(0,0)};
document.getElementById('export').onclick=()=>{let data={map:cfg.mapName,view,spawnEdges:{attacker:attackerSpawnEdge.value,defender:defenderSpawnEdge.value},exportedAt:new Date().toISOString(),agents,abilities,walls,arrows,drawings:strokes,notice:'Vision cones now trace walls for realistic LOS approximation. They stop at drawn wall segments; official game collision geometry is not embedded and cones may not perfectly match in-game hitboxes. Use Attacker/Defender POV switch to rotate the map.'};let blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});let a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='valorant-'+cfg.mapName.toLowerCase().replace(/[^a-z0-9]+/g,'-')+'-strategy.json';a.click();URL.revokeObjectURL(a.href)};
function animate(){anim++;if(abilities.length)draw();requestAnimationFrame(animate)}draw();animate();