import soilData from './soil-profiles.json' with {type:'json'};
export const soils=soilData.profiles;
export const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
export function rng(seed){let a=seed>>>0;return ()=>{a=(a+0x6D2B79F5)>>>0;let t=a;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return ((t^(t>>>14))>>>0)/4294967296;};}
export function hash(x,z,seed=1){let h=Math.imul(x,374761393)^Math.imul(z,668265263)^seed;return Math.imul(h^(h>>>13),1274126177)>>>0;}
export function band(v,[lo,hi],fade){if(!Number.isFinite(v))return 1;if(fade<=0)return Number(v>=lo&&v<=hi);return clamp(Math.min((v-lo+fade)/fade,(hi+fade-v)/fade));}
// Compatibility helper, not a population simulator. Required domain/substrate supplied by caller.
export function suitability(p,e){const soil=e.soil;if(!soil||!p.soils.includes(soil)||!soils[soil])return 0;let s={...soils[soil],...e},marine=p.niche.marine,hostPatch=p.densityUnit==='host_patch';if(marine!==Boolean(e.submerged??(e.domain==='marine')))return 0;if(hostPatch&&!e.host)return 0;if(p.hostRequirement?.kind==='root_hemiparasite'&&e.compatibleRootHost===false)return 0;if(p.hostRequirement?.kind==='climbing_support'&&e.support===false)return 0;
 const z=band(e.elevationM,p.elevationM,100),rain=marine?1:band(e.rainMmYr,p.rainMmYr,250),light=marine?band(e.bottomLightFraction,[p.marineLightMinFraction??.18,1],.05):band(e.sun,p.niche.relativeLightRange,.2),ph=band(s.pH,p.niche.pHRange,.7),depth=p.root.depthM?clamp((e.soilDepthM??s.depthM)/Math.max(.005,p.niche.minRootableDepthM)):1;
 const d=p.nutrition.demandIndex01,fix=p.nFixationPotential&&e.symbiont?.active? .2:0,nutrient=Math.min(clamp((s.N+fix)/d.N),clamp(s.P/d.P),clamp(s.K/d.K));
 const sal=e.salinity??(Number.isFinite(e.salinityPSU)?clamp(e.salinityPSU/35):0),salt=marine?1:1-clamp(Math.max(0,sal-p.saltTolerance)),water=marine?1:1-clamp(Math.max(0,(e.waterlogging01??e.waterlogging??0)-p.waterloggingTolerance));return z*rain*light*ph*depth*salt*water*(.35+.65*nutrient);
}
export function rootCohesionKPa(p,{depthM,soilDepthM,occupancy=1,ageFraction=1,yearsDead=0,orientation=.3}){const r=p.root,D=Math.min(r.depthM,soilDepthM);if(D<=0||depthM<0||depthM>=D)return 0;const k=r.profile==='deep_exponential'?2:4;return 1000*r.tensileMPa*r.surfaceRAR*Math.exp(-k*depthM/D)*clamp(occupancy)*clamp(ageFraction)*Math.pow(.5,Math.max(0,yearsDead)/r.decayHalfLifeYr)*clamp(orientation);}
export function chooseLOD(heightM,distanceM,viewportPx,fovRad,previous){let px=heightM*viewportPx/(2*Math.max(.1,distanceM)*Math.tan(fovRad/2));let cuts=[180,45,8,1.5],next=cuts.findIndex(c=>px>=c);if(next<0)next=4;if(previous!=null&&previous!==next){let cut=cuts[Math.min(previous,next)];if(px>cut*.85&&px<cut*1.15)return previous;}return next;}
// Mixed root area allocation with bounded overlapping occupancy; inputs must be fractions of a local cell.
// Does not sum a full root strength per individual; independent species occupancies are normalized if total > 1.
export function mixedRootCohesionKPa(contributions,depthM,soilDepthM){let sum=contributions.reduce((a,x)=>a+clamp(x.occupancy),0),den=Math.max(1,sum);return contributions.reduce((a,x)=>a+rootCohesionKPa(x.plant,{...x,depthM,soilDepthM,occupancy:clamp(x.occupancy)/den}),0);}
