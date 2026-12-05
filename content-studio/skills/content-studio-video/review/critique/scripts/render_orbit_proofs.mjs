// Render independent model views from a project's registered Remotion audit composition.
import fs from 'node:fs/promises';
import {readFileSync} from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';

// One profile catalogue drives the renderer's blank review form and the
// checkpoint's mandatory object-specific 4.5 gates.
const qualityProfiles=JSON.parse(readFileSync(new URL('../references/quality-profiles.json',import.meta.url),'utf8'));

export const directions={
  front:[0,.16],right:[Math.PI/2,.16],back:[Math.PI,.16],left:[-Math.PI/2,.16],
  above:[0,1.25],below:[0,-1.10],
};
const safeName=value=>typeof value==='string'&&/^[a-z0-9][a-z0-9_-]*$/i.test(value);

export function validateManifest(manifest){
  if(!Array.isArray(manifest?.assets)||!manifest.assets.length)throw new Error('Declare assets to review');
  const seen=new Set();
  for(const asset of manifest.assets){
    if(!safeName(asset.id)||seen.has(asset.id))throw new Error('Asset IDs must be unique safe names');
    seen.add(asset.id);
    if(!Object.hasOwn(qualityProfiles,asset.quality_profile))
      throw new Error(`${asset.id}: select a quality_profile from ${Object.keys(qualityProfiles).join(', ')}`);
    if(!Array.isArray(asset.target)||asset.target.length!==3||asset.target.some(x=>!Number.isFinite(x))||
       !Number.isFinite(asset.distance)||asset.distance<=0)throw new Error(`${asset.id}: declare target and distance`);
    // Even a static prop must survive five meaningful film states: camera,
    // light, occlusion, or an interacting part may change around it.
    if(!Array.isArray(asset.states)||asset.states.length<5)
      throw new Error(`${asset.id}: physical 3D assets need at least five distinct action or shot states`);
    const stateNames=new Set(),stateTimes=new Set();
    for(const state of asset.states){
      if(!safeName(state.name)||stateNames.has(state.name)||!Number.isFinite(state.seconds)||state.seconds<0||stateTimes.has(state.seconds))
        throw new Error(`${asset.id}: state names and times must be distinct and valid`);
      stateNames.add(state.name);stateTimes.add(state.seconds);
    }
  }
  return manifest;
}

const reviewCategories=asset=>['construction','surface','shot',
  ...(!asset.static?['animation']:[]),...(asset.reactive?['reaction']:[])];
// Mirror score_objects.py's detailed axes so the review form exposes the
// exact independent scores that the checkpoint will require.
const detailAxes={construction:['silhouette','proportions','assembly','clearance'],
  surface:['material','lighting','depth'],
  animation:['kinematics','rotation','contact','timing','stability'],
  shot:['framing','continuity','context'],
  reaction:['environment','atmosphere','coupling']};
const diagnosticNames=asset=>['intersection','attachments','camera_crop',
  ...(!asset.static?['pivot_rotation','contact_path']:[]),
  ...(asset.reactive?['environment_coupling']:[])];

export function createReviewTemplate(manifest,records){
  // The renderer supplies proof identity only. It never awards quality scores;
  // the reviewer must inspect each state/view and fill every applicable axis.
  return {minimum_per_category:4.5,
    review_kind:'Rendered physical 3D proof; judgments pending',
    assets:manifest.assets.map(asset=>{
      const byCell=new Map(records.filter(row=>row.id===asset.id).map(row=>[`${row.state}/${row.view}`,row]));
      const states=asset.states.map(state=>state.name);
      const views=Object.keys(directions);
      const frames=Object.fromEntries(states.map(state=>[state,Object.fromEntries(views.map(view=>{
        const record=byCell.get(`${state}/${view}`);
        if(!record)throw new Error(`${asset.id}: missing rendered proof ${state}/${view}`);
        return [view,{evidence:record.file,sha256:record.sha256,seconds:record.seconds,
          visibility:'unreviewed',observation:null,
          scores:Object.fromEntries(reviewCategories(asset).map(category=>[category,null]))}];
      }))]));
      return {id:asset.id,representation:'physical3d',static:!!asset.static,
        reactive:!!asset.reactive,states,views,
        quality_profile:asset.quality_profile,
        quality_facets:Object.fromEntries(qualityProfiles[asset.quality_profile].map(axis=>[
          axis,{score:null,evidence:null,observation:null}])),
        detail:Object.fromEntries(reviewCategories(asset).map(category=>[
          category,Object.fromEntries(detailAxes[category].map(axis=>[axis,null]))])),
        proof:{views:Object.fromEntries(views.map(view=>[view,{
          evidence:frames[states[0]][view].evidence,visibility:'unreviewed',observation:null}])),
        states:Object.fromEntries(states.map(state=>[state,{
          evidence:frames[state].front.evidence,visibility:'unreviewed',observation:null}])),
        frames,diagnostics:Object.fromEntries(diagnosticNames(asset).map(name=>[name,{
          result:'open',evidence:null,observation:null}]))}};
    })};
}

function argsToObject(argv){
  const options={};
  for(let i=0;i<argv.length;i+=2){
    if(!argv[i]?.startsWith('--')||!argv[i+1])throw new Error('Use --project --entry --composition --manifest --out');
    options[argv[i].slice(2)]=argv[i+1];
  }
  for(const key of ['project','entry','composition','manifest','out'])if(!options[key])throw new Error(`Missing --${key}`);
  return options;
}

export async function main(argv=process.argv.slice(2)){
  const options=argsToObject(argv);
  const manifest=validateManifest(JSON.parse(await fs.readFile(options.manifest,'utf8')));
  const root=path.resolve(options.project),out=path.resolve(options.out);
  const require=createRequire(path.join(root,'package.json'));
  const {bundle}=require('@remotion/bundler');
  const {openBrowser,renderStill,selectComposition}=require('@remotion/renderer');
  await fs.mkdir(out,{recursive:true});
  const serveUrl=await bundle({entryPoint:path.resolve(options.entry),outDir:path.join(out,'bundle'),
    publicDir:path.join(root,'assets'),onProgress:()=>{},webpackOverride:config=>({
      ...config,resolve:{...config.resolve,modules:[path.join(root,'node_modules'),...(config.resolve?.modules??['node_modules'])]},
    })});
  const chromiumOptions={gl:'angle'};
  const browser=await openBrowser('chrome',{chromiumOptions,logLevel:'error'});
  const records=[];
  try{
    for(const asset of manifest.assets)for(const state of asset.states)for(const [view,[angle,elevation]] of Object.entries(directions)){
      const inputProps={...asset.props,objectId:asset.id,seconds:state.seconds,angle,elevation,
        target:asset.target,distance:asset.distance};
      const shared={serveUrl,puppeteerInstance:browser,chromiumOptions,logLevel:'error'};
      const composition=await selectComposition({...shared,id:options.composition,inputProps});
      const filename=`${asset.id}-${state.name}-${view}.jpg`;
      await renderStill({...shared,composition,inputProps,frame:0,scale:.55,imageFormat:'jpeg',
        output:path.join(out,filename)});
      const sha256=createHash('sha256').update(await fs.readFile(path.join(out,filename))).digest('hex');
      records.push({id:asset.id,state:state.name,seconds:state.seconds,view,file:filename,sha256});
    }
    // Seal the proof before browser shutdown: Chromium can stall while closing
    // on Windows even after every still has been rendered successfully.
    await fs.writeFile(path.join(out,'proof-index.json'),JSON.stringify({assets:manifest.assets.length,views:records},null,2)+'\n');
    await fs.writeFile(path.join(out,'proof-review-template.json'),
      JSON.stringify(createReviewTemplate(manifest,records),null,2)+'\n');
  }finally{
    const closed=await Promise.race([browser.close({silent:true}).then(()=>true),
      new Promise(resolve=>setTimeout(()=>resolve(false),10000))]);
    if(!closed){
      // Release Node's browser handles; its exit listener will terminate the
      // orphaned Chromium tree. Proof files are already complete on disk.
      browser.runner.forgetEventLoop();
      console.warn('Browser shutdown timed out after proof files were sealed');
    }
  }
  console.log(`Rendered ${records.length} model views for ${manifest.assets.length} assets`);
}

if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href){
  main().then(()=>{
    // Remotion can retain a Chromium handle after close timed out on Windows.
    // The proof is sealed, and the runner's process-exit listener kills its tree.
    if(process.platform==='win32')process.exit(0);
  }).catch(error=>{console.error(error.message);process.exit(1);});
}
