import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {test} from 'node:test';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {approvePackage, fingerprint, packageFiles, sha256, verifyPackage, validateSrt, validateChecklist} from '../scripts/package.mjs';
import {transcriptionSegments, toSrt, transcribeDraft, isSpeechText} from '../scripts/transcribe.mjs';
import {sourceRevision} from '../scripts/source-revision.mjs';
import {validatePreflight} from '../scripts/preflight.mjs';
import {HairlineStage, HairlineCacheFigure} from '../skills/content-studio-video/animation/videogen/dist/hairline.js';

const root = path.join(os.tmpdir(), 'content-studio-tests');
fs.mkdirSync(root, {recursive:true});
function fixture(kind='edited') {
  const workspace=fs.mkdtempSync(path.join(root,'content-studio-test-'));
  const channel=path.join(workspace,'sample');
  const draft=path.join(channel,'drafts','001-test');
  fs.mkdirSync(draft,{recursive:true});
  fs.writeFileSync(path.join(draft,'video.mp4'),'test master bytes');
  fs.writeFileSync(path.join(draft,'title.txt'),'Exact title\n');
  fs.writeFileSync(path.join(draft,'description.txt'),'Exact description\n');
  fs.writeFileSync(path.join(draft,'thumbnail.png'),'thumbnail');
  fs.writeFileSync(path.join(draft,'creative.json'),JSON.stringify({themeId:'neutral',styleId:'hairline',format:'long',renderer:kind==='remotion'?'remotion':'manual',choices:['mechanism hook']}));
  fs.writeFileSync(path.join(draft,'draft.json'),JSON.stringify({production:{kind}}));
  writePreflight(draft);
  if(kind==='edited') {
    fs.writeFileSync(path.join(draft,'transcript.json'),JSON.stringify({masterSha256:sha256(path.join(draft,'video.mp4')),segments:[{startMs:0,endMs:1000,text:'Hello'}]}));
    fs.writeFileSync(path.join(draft,'captions.srt'),'1\n00:00:00,000 --> 00:00:01,000\nHello\n');
  } else {
    fs.mkdirSync(path.join(draft,'content'));
    fs.writeFileSync(path.join(draft,'content','video.yaml'),'video:\n  compositionId: Test\n');
  }
  return {workspace,channel,draft};
}
function writePreflight(draft, {complete=true}={}) {
  const base=path.join(draft,'.content-studio','preflight');
  fs.mkdirSync(base,{recursive:true});
  const plan={schema_version:1,kind:'edited',goal:'Reviewed test package',inputs:['test source'],deliverables:['master'],
    system_profile:{machine:{cpu_logical:1}},steps:[{id:'S01',title:'Review sources and rights',route:'inspect',output:'notes',acceptance:'reviewed',required:true}]};
  const digest=createHash('sha256').update(JSON.stringify(plan)).digest('hex');
  fs.writeFileSync(path.join(base,'plan.json'),JSON.stringify(plan));
  fs.writeFileSync(path.join(base,'approval.json'),JSON.stringify({plan_sha256:digest,review_note:'User reviewed'}));
  fs.writeFileSync(path.join(base,'checklist.json'),JSON.stringify({plan_sha256:digest,items:[{id:'S01',status:complete?'done':'pending',evidence:complete?['reviewed source']:[],reason:''}]}));
}
function cleanup(workspace) {
  const resolved=path.resolve(workspace);
  if(!resolved.startsWith(root+path.sep) || fs.lstatSync(resolved).isSymbolicLink()) throw new Error('Unsafe test cleanup');
  fs.rmSync(resolved,{recursive:true,force:true});
}
function writeDetailedReviewGate(draft,scores) {
  const research=path.join(draft,'research');
  const inventoryFile=path.join(research,'object-inventory.json');
  const inventory=JSON.parse(fs.readFileSync(inventoryFile,'utf8'));
  inventory.require_detailed_reviews=true;
  inventory.inventory_complete=true;
  inventory.temporal_review_required=true;
  inventory.detailed_reviews=inventory.ids.map(id=>({id,views:['front'],states:['held'],static:true}));
  fs.writeFileSync(inventoryFile,JSON.stringify(inventory));
  scores.checkpoint.detailed_required=true;
  scores.checkpoint.temporal_required=true;
  scores.checkpoint.open_detailed={};
  scores.checkpoint.open_temporal_frames=[];
  fs.writeFileSync(path.join(research,'master-object-scores.json'),JSON.stringify(scores));
  fs.writeFileSync(path.join(research,'temporal-audit.json'),JSON.stringify({
    render_sha256:sha256(path.join(draft,'video.mp4')),candidates:[],frames_decoded:7200,
  }));
}
function writeChecklist(draft, mutate = null) {
  const items=Array.from({length:17},(_,index)=>({
    id:`C${String(index+1).padStart(2,'0')}`,
    phase:'pre_publish',
    status:'done',
    evidence:['reviewed'],
    reason:'',
    note:'reviewed',
  }));
  if(mutate) mutate(items);
  fs.writeFileSync(path.join(draft,'lifecycle-checklist.json'),JSON.stringify({items}));
}

test('main lifecycle checklist blocks approval until every item is covered',()=>{
  const {workspace,draft}=fixture();
  try {
    writeChecklist(draft,(items)=>{items[0].status='pending';});
    assert.throws(()=>approvePackage(draft,'001-test','Reviewed'),/Lifecycle checklist incomplete: C01: pending/);
    writeChecklist(draft,(items)=>{items[0].status='not_applicable';items[0].reason='';});
    assert.throws(()=>approvePackage(draft,'001-test','Reviewed'),/C01: not_applicable without reason/);
    writeChecklist(draft);
    approvePackage(draft,'001-test','Reviewed with checklist');
    assert.equal(validateChecklist(draft,'pre_publish').items.length,17);
  } finally {cleanup(workspace);}
});

test('production plan approval and checklist block stale or unfinished packages',()=>{
  const {workspace,draft}=fixture();
  try {
    writePreflight(draft,{complete:false});
    assert.throws(()=>approvePackage(draft,'001-test','Reviewed'),/Preflight checklist incomplete: S01/);
    writePreflight(draft);
    assert.equal(validatePreflight(draft,'complete').checklist.items[0].status,'done');
    const file=path.join(draft,'.content-studio','preflight','plan.json');
    const changed=JSON.parse(fs.readFileSync(file,'utf8'));
    changed.goal='Changed after review';
    fs.writeFileSync(file,JSON.stringify(changed));
    assert.throws(()=>approvePackage(draft,'001-test','Reviewed'),/stale/);
  } finally {cleanup(workspace);}
});

test('a main lifecycle draft cannot approve without its checklist',()=>{
  const {workspace,draft}=fixture();
  try {
    fs.writeFileSync(path.join(draft,'draft.json'),JSON.stringify({production:{kind:'edited'},lifecycle:'main'}));
    assert.throws(()=>approvePackage(draft,'001-test','Reviewed'),/requires lifecycle-checklist.json/);
  } finally {cleanup(workspace);}
});

test('one approval fingerprints edited inputs and rejects a changed master',()=>{
  const {workspace,draft}=fixture();
  try {
    assert.throws(()=>approvePackage(draft,'001-test',''),/Approval note/);
    approvePackage(draft,'001-test','Reviewed final export and thumbnail');
    assert.equal(verifyPackage(draft,'001-test').files.master,path.join(draft,'video.mp4'));
    fs.appendFileSync(path.join(draft,'video.mp4'),'changed');
    assert.throws(()=>verifyPackage(draft,'001-test'),/transcript\/captions do not match/);
  } finally {cleanup(workspace);}
});

test('edited draft approves without transcript or captions',()=>{
  const {workspace,draft}=fixture();
  try {
    fs.rmSync(path.join(draft,'transcript.json'));
    fs.rmSync(path.join(draft,'captions.srt'));
    approvePackage(draft,'001-test','Reviewed vlog without transcript or captions');
    const files=verifyPackage(draft,'001-test').files;
    assert.equal(files.transcript,undefined);
    assert.equal(files.subtitles,undefined);
  } finally {cleanup(workspace);}
});

test('cinematic approval rejects missing, incomplete, stale and short review evidence',()=>{
  const {workspace,draft}=fixture();
  try {
    const creative=path.join(draft,'creative.json');
    fs.writeFileSync(creative,JSON.stringify({...JSON.parse(fs.readFileSync(creative,'utf8')),
      renderer:'cinematic-film-skia',format:'landscape'}));
    const approve=()=>approvePackage(draft,'001-test','Reviewed cinematic master');
    assert.throws(approve,/needs an object inventory/);
    const research=path.join(draft,'research');
    const traceDir=path.join(draft,'.content-studio','critique','master');
    for(const folder of [research,traceDir]) fs.mkdirSync(folder,{recursive:true});
    const master=sha256(path.join(draft,'video.mp4'));
    const write=(file,value)=>fs.writeFileSync(file,JSON.stringify(value));
    const traceFile=path.join(traceDir,'frame-trace.json');
    const scoresFile=path.join(research,'master-object-scores.json');
    const trace={inputs:{master:{sha256:master,video_seconds:239.99}},decoded_frames:{master:7200}};
    const review={status:'matched',reference:{motion:null},candidate:{appearance:{form:4.5,material:4.5,staging:4.5},motion:null}};
    const scores={checkpoint:{stage:'master',render_sha256:master,ready:true,open_ids:[],minimum_axis_score:4.5},
      objects:[{id:'mirror',...review},{id:'camera-handoff',...review}]};
    write(path.join(research,'object-inventory.json'),{ids:['mirror','camera-handoff']});
    write(traceFile,trace);
    write(scoresFile,{...scores,objects:scores.objects.slice(0,1)});
    assert.throws(approve,/cover the entire inventory/);
    write(scoresFile,{...scores,checkpoint:{...scores.checkpoint,render_sha256:'old'}});
    assert.throws(approve,/scores must match the exact master/);
    write(scoresFile,{...scores,checkpoint:{...scores.checkpoint,ready:false,open_ids:['mirror']}});
    assert.throws(approve,/unresolved findings/);
    write(scoresFile,scores);
    assert.throws(approve,/at least four minutes/);
    trace.inputs.master.video_seconds=240;
    write(traceFile,trace);
    assert.throws(approve,/detailed part, view, action and temporal reviews/);
    writeDetailedReviewGate(draft,scores);
    approve();
    assert.equal(verifyPackage(draft,'001-test').files.objectScores,scoresFile);
    fs.appendFileSync(scoresFile,'\n');
    assert.throws(()=>verifyPackage(draft,'001-test'),/objectScores changed since package approval/);
  } finally {cleanup(workspace);}
});

test('Revise Labs Remotion Shorts require resolved object scores for the exact master',()=>{
  const {workspace,draft}=fixture('remotion');
  try {
    fs.writeFileSync(path.join(draft,'draft.json'),JSON.stringify({channel:'revise-labs',production:{kind:'remotion'}}));
    const creative=path.join(draft,'creative.json');
    fs.writeFileSync(creative,JSON.stringify({...JSON.parse(fs.readFileSync(creative,'utf8')),format:'shorts'}));
    const approve=()=>approvePackage(draft,'001-test','Reviewed Short');
    assert.throws(approve,/Revise Labs animation video needs an object inventory/);
    const research=path.join(draft,'research');
    const trace=path.join(draft,'.content-studio','critique','master');
    fs.mkdirSync(research,{recursive:true});
    fs.mkdirSync(trace,{recursive:true});
    const master=sha256(path.join(draft,'video.mp4'));
    fs.writeFileSync(path.join(research,'object-inventory.json'),JSON.stringify({ids:['file-shard']}));
    fs.writeFileSync(path.join(trace,'frame-trace.json'),JSON.stringify({inputs:{master:{sha256:master,video_seconds:64}},decoded_frames:{master:1920}}));
    const file=path.join(research,'master-object-scores.json');
    const checkpoint={stage:'proof',render_sha256:master,ready:true,open_ids:[]};
    const candidate={appearance:{form:5,material:4,staging:5},motion:{mechanics:5,timing:4,continuity:5}};
    const objects=[{id:'file-shard',status:'matched',reference:{motion:{...candidate.motion}},candidate}];
    const writeScores=()=>fs.writeFileSync(file,JSON.stringify({checkpoint,objects}));
    writeScores();
    assert.throws(approve,/scores must match the exact master/);
    checkpoint.stage='master';
    writeScores();
    assert.throws(approve,/4\.5\/5 on every applicable axis/);
    checkpoint.minimum_axis_score=4.5;
    writeScores();
    assert.throws(approve,/4\.5\/5 on every applicable axis/);
    candidate.appearance.material=4.5;
    writeScores();
    assert.throws(approve,/4\.5\/5 on every applicable axis/);
    candidate.motion.timing=4.75;
    writeScores();
    assert.throws(approve,/4\.5\/5 on every applicable axis/);
    candidate.motion.timing=4.5;
    writeScores();
    assert.throws(approve,/detailed part, view, action and temporal reviews/);
    writeDetailedReviewGate(draft,{checkpoint,objects});
    assert.equal(approve().files.objectScores,sha256(file));
  } finally {cleanup(workspace);}
});

test('creative record and edited captions are approval gates',()=>{
  const {workspace,draft}=fixture();
  try {
    fs.rmSync(path.join(draft,'creative.json'));
    assert.throws(()=>approvePackage(draft,'001-test','Reviewed'),/creative.json/);
    fs.writeFileSync(path.join(draft,'creative.json'),JSON.stringify({themeId:'neutral',styleId:'manual',format:'long',renderer:'manual',choices:[]}));
    fs.rmSync(path.join(draft,'captions.srt'));
    assert.throws(()=>approvePackage(draft,'001-test','Reviewed'),/captions.srt/);
  } finally {cleanup(workspace);}
});

test('Remotion package uses the same approval gate and shared dry-run publisher',()=>{
  const {workspace,channel,draft}=fixture('remotion');
  try {
    const config=path.join(workspace,'channels.json');
    fs.writeFileSync(config,'\uFEFF'+JSON.stringify({workspace,channels:{sample:{name:'Sample'}}}));
    const cli=path.resolve('content-studio/scripts/cli.mjs');
    const invoke=(...args)=>spawnSync(process.execPath,[cli,'publish','--channel','sample','--draft','001-test','--config',config,...args],{encoding:'utf8'});
    const now=invoke();
    assert.equal(now.status,0,now.stderr);
    assert.equal(JSON.parse(now.stdout).dryRun,true);
    const future=invoke('--at','2030-12-01T18:00:00+05:30');
    assert.equal(future.status,0,future.stderr);
    assert.equal(JSON.parse(future.stdout).publishAt,'2030-12-01T12:30:00.000Z');
    const instagram=invoke('--platform','instagram');
    assert.equal(instagram.status,0,instagram.stderr);
    assert.equal(JSON.parse(instagram.stdout).platform,'instagram');
    assert.notEqual(invoke('--platform','instagram','--at','2030-12-01T18:00:00+05:30').status,0);
    assert.match(invoke('--confirm').stderr,/approval is missing/);
    assert.throws(()=>approvePackage(draft,'001-test','Reviewed'),/Authored animation video needs an object inventory/);
    const master=sha256(path.join(draft,'video.mp4'));
    const research=path.join(draft,'research');
    const trace=path.join(draft,'.content-studio','critique','master');
    fs.mkdirSync(research,{recursive:true});
    fs.mkdirSync(trace,{recursive:true});
    fs.writeFileSync(path.join(research,'object-inventory.json'),JSON.stringify({ids:['mechanism']}));
    fs.writeFileSync(path.join(trace,'frame-trace.json'),JSON.stringify({inputs:{master:{sha256:master,video_seconds:240}},decoded_frames:{master:7200}}));
    const scoresFile=path.join(research,'master-object-scores.json');
    const scores={
      checkpoint:{stage:'master',render_sha256:master,ready:true,open_ids:[],minimum_axis_score:4},
      objects:[{id:'mechanism',status:'matched',reference:{motion:null},candidate:{appearance:{form:4,material:4,staging:4},motion:null}}],
    };
    fs.writeFileSync(scoresFile,JSON.stringify(scores));
    assert.throws(()=>approvePackage(draft,'001-test','Reviewed'),/4\.5\/5 on every applicable axis/);
    // Recreate the hash-bound record issued by the former package gate.
    const previousFiles=packageFiles(draft,'001-test',{requireCurrentObjectReview:true});
    fs.writeFileSync(path.join(draft,'package-approval.json'),JSON.stringify({
      approvedAt:'2026-11-01T00:00:00Z',note:'Reviewed under the 4/5 floor',files:fingerprint(previousFiles),
    }));
    assert.equal(verifyPackage(draft,'001-test').files.objectScores,scoresFile);
    scores.checkpoint.minimum_axis_score=4.5;
    scores.objects[0].candidate.appearance={form:4.5,material:4.5,staging:4.5};
    fs.writeFileSync(scoresFile,JSON.stringify(scores));
    assert.throws(()=>verifyPackage(draft,'001-test'),/objectScores changed since package approval/);
    writeDetailedReviewGate(draft,scores);
    approvePackage(draft,'001-test','Reviewed Remotion master and package');
    assert.ok(verifyPackage(draft,'001-test').files.objectScores);
    assert.match(sourceRevision(channel,draft),/^approved:[a-f0-9]{64}$/);
  } finally {cleanup(workspace);}
});

test('caption gate rejects overlaps and timestamps beyond the export',()=>{
  const {workspace,draft}=fixture();
  try {
    const captions=path.join(draft,'captions.srt');
    fs.writeFileSync(captions,'1\n00:00:00,000 --> 00:00:02,000\nOne\n\n2\n00:00:01,000 --> 00:00:03,000\nTwo\n');
    assert.throws(()=>validateSrt(captions,5),/invalid timing/);
    fs.writeFileSync(captions,'1\n00:00:04,000 --> 00:00:06,000\nToo late\n');
    assert.throws(()=>validateSrt(captions,5),/invalid timing/);
  } finally {cleanup(workspace);}
});

test('new physical 3D approvals fingerprint the resolved exact-master scene report',()=>{
  const {workspace,draft}=fixture('remotion');
  try {
    const research=path.join(draft,'research');
    const trace=path.join(draft,'.content-studio','critique','master');
    fs.mkdirSync(research,{recursive:true});
    fs.mkdirSync(trace,{recursive:true});
    const master=sha256(path.join(draft,'video.mp4'));
    const inventoryPath=path.join(research,'object-inventory.json');
    fs.writeFileSync(inventoryPath,JSON.stringify({ids:['mechanism']}));
    fs.writeFileSync(path.join(trace,'frame-trace.json'),JSON.stringify({
      inputs:{master:{sha256:master,video_seconds:240}},decoded_frames:{master:7200},
    }));
    writeDetailedReviewGate(draft,{
      checkpoint:{stage:'master',render_sha256:master,ready:true,open_ids:[],minimum_axis_score:4.5},
      objects:[{id:'mechanism',status:'matched',reference:{motion:null},candidate:{
        appearance:{form:4.5,material:4.5,staging:4.5},motion:null,
      }}],
    });
    const inventory=JSON.parse(fs.readFileSync(inventoryPath,'utf8'));
    inventory.detailed_reviews[0].representation='physical3d';
    fs.writeFileSync(inventoryPath,JSON.stringify(inventory));
    const approve=()=>approvePackage(draft,'001-test','Reviewed scene and master');
    assert.throws(approve,/needs research\/scene-master-report\.json/);

    const legacy=packageFiles(draft,'001-test',{requireCurrentObjectReview:true});
    fs.writeFileSync(path.join(draft,'package-approval.json'),JSON.stringify({
      approvedAt:'2026-12-01T00:00:00Z',note:'Reviewed before scene gate',files:fingerprint(legacy),
    }));
    const axes=JSON.parse(fs.readFileSync(new URL(
      '../skills/content-studio-video/review/critique/references/3d-scene-axes.json',import.meta.url),'utf8'));
    const rows=Object.entries(axes).map(([kind,names])=>({
      id:kind,kind,state:'scored',status:'ready_for_review',evidence:'Master at the narrated cue',
      ratings:Object.fromEntries(names.map(axis=>[axis,{score:4.5,observation:'Reviewed at the cue'}])),
    }));
    const reportPath=path.join(research,'scene-master-report.json');
    const writeReport=(overrides={})=>fs.writeFileSync(reportPath,JSON.stringify({
      checkpoint:'master',render_sha256:master,required_ids:rows.map(({id})=>id),artifacts:rows,...overrides,
    }));
    writeReport({render_sha256:'c'.repeat(64)});
    assert.throws(approve,/exact master/);
    assert.ok(verifyPackage(draft,'001-test').files.objectScores);
    writeReport({artifacts:rows.slice(1)});
    assert.throws(approve,/required inventory/);
    rows[0].regression_targets={shared_lighting:5};
    writeReport();
    assert.throws(approve,/unresolved findings/);
    delete rows[0].regression_targets;
    rows[0].ratings.shared_lighting.score=4;
    writeReport();
    assert.throws(approve,/4\.5\/5 on every applicable axis/);
    rows[0].ratings.shared_lighting.score=4.5;
    writeReport();
    assert.equal(approve().files.sceneScores,sha256(reportPath));
    assert.equal(verifyPackage(draft,'001-test').files.sceneScores,reportPath);
    fs.appendFileSync(reportPath,'\n');
    assert.throws(()=>verifyPackage(draft,'001-test'),/sceneScores changed since package approval/);
  } finally {cleanup(workspace);}
});

test('non-speech annotations and garbage are not captions',()=>{
  const segments=transcriptionSegments({transcription:[
    {offsets:{from:0,to:1000},text:'[MUSIC]'},
    {offsets:{from:1000,to:2000},text:'�-�-�-�'},
    {offsets:{from:2000,to:3000},text:'Hello world'},
  ]});
  assert.deepEqual(segments,[{startMs:2000,endMs:3000,text:'Hello world'}]);
  assert.equal(isSpeechText('ʕᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗ'),false);
});

test('a no-speech transcript approves without fake captions',()=>{
  const {workspace,draft}=fixture();
  try {
    fs.writeFileSync(path.join(draft,'transcript.json'),JSON.stringify({
      masterSha256:sha256(path.join(draft,'video.mp4')),durationSeconds:10,speech:false,segments:[]}));
    fs.rmSync(path.join(draft,'captions.srt'));
    approvePackage(draft,'001-test','Reviewed silent travel edit without captions');
    assert.equal(verifyPackage(draft,'001-test').files.subtitles,undefined);
    assert.equal(JSON.parse(fs.readFileSync(path.join(draft,'transcript.json'),'utf8')).speech,false);
  } finally {cleanup(workspace);}
});

test('whisper JSON segments produce timed captions',()=>{
  const segments=transcriptionSegments({transcription:[{offsets:{from:250,to:1250},text:'  Hello world  '}]});
  assert.deepEqual(segments,[{startMs:250,endMs:1250,text:'Hello world'}]);
  assert.match(toSrt(segments),/00:00:00,250 --> 00:00:01,250/);
});

test('edited-export transcription writes caption and representative-frame references',()=>{
  const {workspace,channel,draft}=fixture();
  try {
    const cli=path.join(workspace,'whisper-cli.exe');
    const model=path.join(workspace,'ggml-small.bin');
    fs.writeFileSync(cli,'stub');
    fs.writeFileSync(model,'stub');
    const commands=[];
    const result=transcribeDraft(channel,draft,{cli,model,
      probe:()=>({durationSeconds:10}),
      runCommand:(binary,args,label)=>{
        commands.push({binary,args,label});
        if(label==='whisper.cpp transcription') {
          const prefix=args[args.indexOf('-of')+1];
          fs.writeFileSync(`${prefix}.json`,JSON.stringify({transcription:[
            {offsets:{from:100,end:1000,to:1000},text:'A real sentence'}]}));
        } else {
          fs.writeFileSync(args[args.length-1],'proof');
        }
      }});
    assert.equal(result.segments,1);
    assert.match(fs.readFileSync(result.captions,'utf8'),/A real sentence/);
    assert.equal(commands.filter((entry)=>entry.label==='reference frame').length,3);
    assert.ok(commands.find((entry)=>entry.label==='whisper.cpp transcription').args.includes('auto'));
  } finally {cleanup(workspace);}
});

test('no-speech whisper output writes a no-speech transcript and removes captions',()=>{
  const {workspace,channel,draft}=fixture();
  try {
    const cli=path.join(workspace,'whisper-cli.exe');
    const model=path.join(workspace,'ggml-small.bin');
    fs.writeFileSync(cli,'stub');
    fs.writeFileSync(model,'stub');
    const result=transcribeDraft(channel,draft,{cli,model,language:'en',
      probe:()=>({durationSeconds:10}),
      runCommand:(binary,args,label)=>{
        if(label==='whisper.cpp transcription') {
          assert.ok(args.includes('en'));
          const prefix=args[args.indexOf('-of')+1];
          fs.writeFileSync(`${prefix}.json`,JSON.stringify({transcription:[
            {offsets:{from:0,to:1000},text:'[MUSIC]'},
            {offsets:{from:1000,to:2000},text:'ʕᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗᵗ'}]}));
        } else {
          fs.writeFileSync(args[args.length-1],'proof');
        }
      }});
    assert.equal(result.speech,false);
    assert.equal(result.segments,0);
    assert.equal(result.captions,null);
    assert.equal(fs.existsSync(path.join(draft,'captions.srt')),false);
    const transcript=JSON.parse(fs.readFileSync(path.join(draft,'transcript.json'),'utf8'));
    assert.equal(transcript.speech,false);
    assert.deepEqual(transcript.segments,[]);
  } finally {cleanup(workspace);}
});

test('Hairline stage is deterministic per frame and changes across a motion range',()=>{
  const theme={colors:{text:'#ffffff',accent:'#00bbaa',background:'#09141c'}};
  const draw=(frame)=>renderToStaticMarkup(React.createElement(HairlineStage,{frame,fps:30,durationInFrames:30,theme,figure:HairlineCacheFigure}));
  assert.equal(draw(15),draw(15));
  assert.notEqual(draw(0),draw(15));
  assert.notEqual(draw(15),draw(29));
});
