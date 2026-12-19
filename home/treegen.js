// The tree generator of Justin's 'Island canopy' study (Grove: seeded island trees; its README is in home/TREEGEN.md).
// One seed is one tree at three levels of detail (stand, slope, ridge) with shared height, width, habit, lean, tint.
// Unchanged but for two things: each vertex also carries its brightness factor (7th number: the generator's own
// shading of the triangle's corner, top light and rim dark), and the module's export.
// Pure, dependency-free mesh generation. Coordinates in metres, Y up, RGB in sRGB bytes.
const IslandTrees = (() => {
 const kinds=['laurel','heath','pine','thermophile','palm','willow','mangrove']
 const levels=['stand','slope','ridge'], heights=[15,6,23,8,14,12,7]
 const tau=Math.PI*2, {sin,cos}=Math
 function random(seed){
  let state=seed>>>0
  return (lo=0,hi=1)=>{
   state=(state+0x6d2b79f5)>>>0
   let t=state;t=Math.imul(t^t>>>15,t|1);t^=t+Math.imul(t^t>>>7,t|61)
   return lo+(hi-lo)*((t^t>>>14)>>>0)/4294967296
  }
 }
 const add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]]
 const radial=(a,r,y=0)=>[cos(a)*r,y,sin(a)*r]
 const mix=(a,b,f)=>a.map((x,i)=>x*(1-f)+b[i]*f)
 const rgba=h=>h.match(/../g).map(t=>parseInt(t,16))
 const O=[0,0,0],up=y=>[0,y,0]
 function generate(kind,seed,level,options={}){
  const k=kinds.indexOf(kind),L=levels.indexOf(level)
  if(k<0||L<0||!Number.isInteger(seed)||seed<0||seed>4294967295)throw Error('Expected a known kind, uint32 seed and level')
  // Separate the persistent tree identity from the tessellation stream.
  const identity=seed^Math.imul(k+1,0x9e3779b1)
  const trait=random(identity),r=random(identity^0x45d9f3b)
  const automatic=['column','spreading','mature','sheltered','emergent','windswept','canopy'][Math.floor(trait(0,7))]
  const habit=options.habit||automatic
  const [hScale,wScale,leanScale,depthScale]={
   canopy:[1.21,1.57,.88,1.1],column:[1.06,.73,.6,1.03],spreading:[.82,1.54,1.28,.88],mature:[1,1.18,1,1.03],
   sheltered:[.74,1.07,.75,1.21],emergent:[1.38,.87,.62,.78],windswept:[.9,1.32,2.0,.91]
  }[habit]
  const height=heights[k]*trait(.87,1.14)*hScale
  const spread=trait(.91,1.12)*wScale*(options.width??1),angle=trait(0,tau)
  const drift=radial(angle,trait(.018,.093)*leanScale),girth=trait(.88,1.16),density=trait(.9,1.07)*depthScale
  const giant=habit==='canopy'
  const light=trait(.87,1.12),warm=trait(-9,10)
  const leaf=rgba(['447848','747c3b','356b51','808044','547f43','8ba14b','37764e'][k]).map((x,i)=>x*light+[warm,0,-warm*.6][i])
  const bark=rgba(['665239','74513b','824e35','875d3a','896746','685239','84462f'][k])
  const vertices=[],wood=[]
  let card=null
  function face(a,b,c,col,fa=1,fb=1,fc=1){
   function push(p,f){vertices.push([...p,...col.map((v,i)=>Math.max(0,Math.min(255,v*f+(i===0?Math.max(0,f-1)*35:i===2?Math.max(0,1-f)*13:0)))),f])}
   wood.push(col===bark);push(a,fa);push(b,fb);push(c,fc)
  }
  function limb(a,b,w,end=.48,az=angle){
   const dx=b[0]-a[0],dz=b[2]-a[2]
   const t=Math.hypot(dx,dz)>.001?Math.atan2(dz,dx)+1.57:az
   const rise=b[1]-a[1],len=Math.hypot(dx,dz,rise)
   const side=width=>{
    if(!dx&&!dz)return radial(t,width)
    // Twist the edge across the branch so shallow limbs project with some depth.
    const twist=.51,along=radial(t-Math.PI/2,-width*twist*rise/len,width*twist*Math.hypot(dx,dz)/len)
    return add(radial(t,width*.86),along)
   }
   const u=add(a,side(w)),v=add(a,side(-w)),p=add(b,side(w*end)),q=add(b,side(-w*end))
   face(v,u,p,bark,.65,.95,1.13)
   if(end)face(v,p,q,bark,.65,1.13,.82)
  }
  function trunk(y,w,offset=drift,bottom=0){
   const base=up(bottom),top=add(up(y),L?O:offset)
   w*=girth
   if(L){
    // The first two triangles are always a vertical rectangle centred on the local Y axis.
    const half=w*(L===2?1.15:1)
    card={first:0,count:6,halfWidth:half,bottom,top:y}
    limb(base,top,half,1,0)
   }else{
    const ring=(p,i,f)=>add(p,radial(angle+i*tau/3,w*f))
    for(let i=0;i<3;i++){
     const a=ring(base,i,1.52),b=ring(base,i+1,1.52),c=ring(top,i,.84),d=ring(top,i+1,.84)
     const tone=[.8,.98,.68][i]
     face(a,b,d,bark,.69*tone,.79*tone,1.22*tone);face(a,d,c,bark,.69*tone,1.22*tone,1.07*tone)
    }
   }
   return top
  }
  // High ring to low ring. Each additional rim sample costs one triangle.
  function clump(o,w,h,n,a,depth,brightness,cap=2,under=0){
   const point=(t,f,y)=>add(o,add(radial(a,w*f*cos(t),y),radial(a+Math.PI/2,w*depth*f*sin(t))))
   const rim=Array.from({length:n},(_,i)=>point((i+r(-.12,.12))*tau/n,r(.86,1.13),r(-.18,.12)*h))
   const high=Array.from({length:cap},(_,i)=>point(i*tau/cap,cap===1?.07:r(.42,.63),h*(i?r(.66,.98):1)))
   if(cap===3)face(...high,leaf,1.38*brightness,1.19*brightness,1.27*brightness)
   for(let i=0,j=0;i<n||j<cap;){
    const c=high[j%cap],p=rim[i%n],f=brightness*r(.87,1.12)
    if(cap===1|| (i+.5)*cap<=(j+.5)*n){
     face(c,rim[(i+1)%n],p,leaf,1.27*f,.71*f,.92*f);i++
     if(cap===1&&i===n)break
    }else{face(c,high[(j+1)%cap],p,leaf,1.28*f,1.14*f,.77*f);j++}
   }
   for(let i=0;i<under;i++)face(add(o,up(-Math.min(h*.45,o[1]*.63))),rim[i],rim[(i+1)%n],leaf,.43*brightness,.76*brightness,.82*brightness)
   return rim
  }
  if(kind==='pine'){
   // A buried trunk ends inside the middle whorl. The leader is entirely green.
   const foot=trait(.175,.238)+({sheltered:-.045,emergent:.065,spreading:.025}[habit]||0)
   const width=trait(.235,.293)*spread,leader=trait(.65,.755)
   const broad=habit==='spreading'||giant,swept=habit==='windswept'
   const fan=giant?1.61:broad?1.35:habit==='column'?.84:1
   const offset=radial(angle,swept?.28:broad?.091:.025)
   const leanAt=y=>add(tip.map(x=>x*y),offset.map(x=>x*Math.max(0,(y-.32)/.68)))
   const tip=drift.map(t=>t*.31)
   trunk(.565,.033,tip.map(x=>x*.56))
   const tiers=L===0?[[leader,.53*fan,1,7],[.54,.79*fan,.858,7],[.38,.97,.706,8],[foot,broad?.82:1,.56,8]]:
    L===1?[[leader,.62*fan,1,5],[.46,.9*Math.sqrt(fan),.83,6],[foot,1,.627,6]]:[[.55,.8*fan,1,4],[foot,1.11,.745,4]]
   tiers.forEach(([y,w,peak,n],i)=>{
    const a=angle+i*2.4,center=add(up(y),leanAt(y)),apex=add(up(peak),leanAt(peak))
    const rim=Array.from({length:n},(_,j)=>add(center,radial(a+(j+r(-.11,.11))*tau/n,width*w*r(.81,1.15),r(-.05,.046))))
    const shade=1.1-.29*i/(tiers.length-1)
    rim.forEach((p,j)=>{
     const q=rim[(j+1)%n],f=shade*r(.86,1.13)
     face(apex,q,p,leaf,1.35*f,.71*f,.93*f)
     if(!L&&(j===1||j===Math.floor(n*.62))){
      const root=mix(center,apex,.42),end=add(mix(p,q,.45),radial(a+(j+.5)*tau/n,width*w*.35,r(-.045,.015)))
      face(root,p,end,leaf,1.15*f,.75*f,.94*f);face(root,end,q,leaf,1.19*f,.74*f,.69*f)
     }
    })
   })
  }else if(kind==='palm'){
   const joint=trunk(trait(.62,.76),giant?.054:.041),length=trait(.33,.41)*spread
   const n=[14,8,6][L]
   for(let i=0;i<n;i++){
    const a=angle+i*2.39996,f=i===0?1:i===1?0:((i*.618)%1)*.94
    const w=length*(1-.52*f),elbow=add(joint,radial(a,w*.61,.081+.192*f))
    const end=add(joint,radial(a,w,r(-.23,-.17)+f*.407)),side=radial(a+1.57,(L===2?.178:L?.092:.075)*spread)
    const p=add(elbow,side),q=add(elbow,side.map(x=>-x)),b=.81+.32*f
    if(L===2)face(joint,p,end,leaf,.57,1.33*b,.83*b)
    else{
     face(joint,p,q,leaf,.58,1.29*b,1.1*b);face(p,end,q,leaf,1.31*b,.68*b,1.01*b)
     if(!L)face(q,add(end,radial(a+.75,.063,-.034)),elbow,leaf,.88*b,.67*b,1.26*b)
    }
   }
   if(L===2)for(let i=0;i<2;i++)face(add(joint,radial(angle+i*1.57,.12)),add(joint,radial(angle+i*1.57,-.12)),add(joint,radial(angle+i*1.57,.12,.27)),leaf,.84,.68,1.34)
  }else if(kind==='willow'){
   const joint=trunk(trait(.63,.76),giant?.071:.056),w=.473*spread
   const n=[11,8,4][L],rim=clump(joint,w,.292,n,angle,.95,1,L?1:3)
   rim.forEach((p,i)=>{
    const q=rim[(i+1)%n],end=mix(p,q,r(.29,.71));end[1]=r(.044,.27)/density
    face(p,q,end,leaf,1.14,.91,.55)
    if(!L){
     const blade=add(mix(p,q,.33),radial(angle+i*tau/n,.055,-.19))
     face(p,blade,add(end,up(-.028)),leaf,.97,1.09,.72)
     face(q,mix(q,joint,.22),[q[0]*1.04,r(.05,.26),q[2]*1.04],leaf,.93,.72,.65)
     if(i%4===0)limb(mix(O,joint,.48),p,.024,0)
    }
   })
  }else{
   const wet=k===6,dry=k===3,heath=k===1
   const forkY=wet?.355:heath?.14:dry?.21:giant?.365:.28
   const joint=trunk(L===2?(heath?.51:dry?.78:.71):forkY,wet?.049:heath?.06:dry?.059:giant?.063:.049,drift,wet?.307:0)
   if(wet){
    const n=[4,3,3][L]
    for(let i=0;i<n;i++){
     const a=angle+i*tau/n,foot=radial(a,r(.28,.46)*spread,.022),base=L?up(.335):add(drift,up(.334))
     if(!L){const knee=add(mix(foot,base,.26),up(.16));limb(foot,knee,.029,.72);limb(knee,base,.028,.76)}
     else limb(foot,base,.044,L===1?.53:0)
    }
   }
   const center=add(dry?radial(angle,.166*spread):O,drift.map(x=>x*.56))
   if(L===2){
    if(heath)for(let i=0;i<2;i++)clump(add(radial(angle+i*Math.PI,.108),up(.22)),.246*spread,.78-i*.16,3,angle+i,.96,1-i*.14,1)
    else{
     const h=(wet?.412:dry?.346:.498)*density
     clump(add(center,up(1-h)),(wet?.64:dry?.725:.519)*spread,h,wet?3:4,angle,dry?.72:.96,1,2)
    }
   }else{
    const wide=giant&&!heath&&!wet
    const n=heath?(L?3:5):wide?(L?3:5):(L?2:3)
    for(let i=0;i<n;i++){
     const a=angle+(wide?i*tau/(L?3:4):L&&!heath?i*Math.PI:i*2.4),offset=(heath?.181:dry?.339:wet?.28:.207)*spread
     const h=Math.min(.596,(heath?.52:dry?.237:wet?.309:.346)*density)
     const p=add(center,radial(a,offset*(wide?1.22:1)*(L&&!heath?.74:i?r(.84,1.1):.09),1-h-(i?r(.05,.186):0)))
     const end=add(p,up(h*.8))
     if(wide)limb(joint,end,.034,L?0:.54)
     else if(!L){const bend=add(mix(joint,end,.41),radial(a+.86,.067,-.035));limb(joint,bend,.034,.65);limb(bend,end,.023,0)}
     else limb(joint,end,.034,heath||wet?0:.46)
     if(wide)clump(p,(dry?.341:.284)*spread*(L?1.27:1),h,L?4:5,a,.87,1.08-i*.047,2,L?0:2)
     else clump(p,(heath?.199:dry?.392:wet?.423:.339)*spread*(L?1.13:1),h,heath||wet?4:5,dry?angle:a,dry?.74:.96,1.04-i*.054,heath?(L||i>1?1:2):L?2:3,L?0:heath||wet?1:3)
    }
   }
  }
  // Crown footprint correction is shared by all instances of an LOD in a stand.
  if(options.footprint){
   const f=options.footprint[level]??1
   for(let i=card?.count||0;i<vertices.length;i++){vertices[i][0]*=f;vertices[i][2]*=f}
  }
  if(k===6)for(const point of vertices)point[1]=Math.max(0,point[1]-.022*Math.max(0,1-point[1]/.1))
  const scale=height/Math.max(...vertices.map(p=>p[1]))
  for(const v of vertices)for(let j=0;j<3;j++)v[j]*=scale
  if(card)for(const field of ['bottom','top','halfWidth'])card[field]*=scale
  return {kind,seed,level,habit,height,vertices,wood,card,triangles:vertices.length/3}
 }
 // World-space offsets for a yaw-rotated instance. Use the camera direction relative to the tree.
 function orient(mesh,yaw,cameraYaw){
  const c=cos(yaw),s=sin(yaw),right=cos(cameraYaw),back=-sin(cameraYaw)
  return mesh.vertices.map(([x,y,z,...color],i)=>i<(mesh.card?.count||0)?
   [x*right,y,x*back,...color]:[x*c-z*s,y,x*s+z*c,...color])
 }
 return {generate,orient,kinds,levels,heights,random}
})()
export default IslandTrees;
