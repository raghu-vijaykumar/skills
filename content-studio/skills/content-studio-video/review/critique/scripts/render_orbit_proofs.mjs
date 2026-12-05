// Render independent model views from a project's registered Remotion audit composition.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';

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
    if(!Array.isArray(asset.target)||asset.target.length!==3||asset.target.some(x=>!Number.isFinite(x))||
       !Number.isFinite(asset.distance)||asset.distance<=0)throw new Error(`${asset.id}: declare target and distance`);
    if(!Array.isArray(asset.states)||asset.states.length<(asset.static?1:5))
      throw new Error(`${asset.id}: moving assets need rest, onset, contact, maximum travel and settled states`);
    const stateNames=new Set();
    for(const state of asset.states){
      if(!safeName(state.name)||stateNames.has(state.name)||!Number.isFinite(state.seconds)||state.seconds<0)
        throw new Error(`${asset.id}: state names and times must be unique and valid`);
      stateNames.add(state.name);
    }
  }
  return manifest;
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
      records.push({id:asset.id,state:state.name,seconds:state.seconds,view,file:filename});
    }
  }finally{await browser.close({silent:true});}
  await fs.writeFile(path.join(out,'proof-index.json'),JSON.stringify({assets:manifest.assets.length,views:records},null,2)+'\n');
  console.log(`Rendered ${records.length} model views for ${manifest.assets.length} assets`);
}

if(process.argv[1]&&import.meta.url===pathToFileURL(path.resolve(process.argv[1])).href){
  main().catch(error=>{console.error(error.message);process.exitCode=1;});
}
