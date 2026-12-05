import assert from 'node:assert/strict';
import test from 'node:test';
import {createReviewTemplate,directions,validateManifest} from '../scripts/render_orbit_proofs.mjs';

test('requires all angles and five distinct states for every physical 3D asset',()=>{
  assert.deepEqual(Object.keys(directions),['front','right','back','left','above','below']);
  const asset={id:'boat',quality_profile:'boat',target:[0,1,0],distance:6,states:[
    {name:'rest',seconds:0},{name:'onset',seconds:1},{name:'contact',seconds:2},
    {name:'maximum',seconds:3},{name:'settled',seconds:4},
  ]};
  assert.equal(validateManifest({assets:[asset]}).assets.length,1);
  assert.throws(()=>validateManifest({assets:[{...asset,quality_profile:undefined}]}),/quality_profile/);
  assert.throws(()=>validateManifest({assets:[{...asset,states:asset.states.slice(0,4)}]}),/five|rest/);
  assert.throws(()=>validateManifest({assets:[{...asset,static:true,states:asset.states.slice(0,1)}]}),/five/);
  assert.throws(()=>validateManifest({assets:[{...asset,states:[...asset.states.slice(0,4),{name:'last',seconds:3}]}]}),/distinct/);
});

test('rejects duplicate asset and state IDs',()=>{
  const asset={id:'wheel',quality_profile:'machine',target:[0,0,0],distance:3,static:true,states:[
    {name:'held0',seconds:1},{name:'held1',seconds:2},{name:'held2',seconds:3},
    {name:'held3',seconds:4},{name:'held4',seconds:5}]};
  assert.throws(()=>validateManifest({assets:[asset,asset]}),/unique/);
  assert.throws(()=>validateManifest({assets:[{...asset,static:false,states:Array(5).fill(asset.states[0])}]}),/state names/);
});

test('builds an unscored cell for each rendered physical view and state',()=>{
  const asset={id:'hearth',quality_profile:'fire',target:[0,0,0],distance:3,reactive:true,
    states:Array.from({length:5},(_,i)=>({name:`state${i}`,seconds:i+1}))};
  const manifest=validateManifest({assets:[asset]});
  const records=asset.states.flatMap(state=>Object.keys(directions).map(view=>({
    id:asset.id,state:state.name,seconds:state.seconds,view,
    file:`${asset.id}-${state.name}-${view}.jpg`,sha256:'a'.repeat(64)})));
  const template=createReviewTemplate(manifest,records);
  const item=template.assets[0];
  assert.equal(template.minimum_per_category,4.5);
  assert.equal(Object.keys(item.proof.frames).length,5);
  assert.deepEqual(Object.keys(item.proof.frames.state0),Object.keys(directions));
  assert.deepEqual(Object.keys(item.proof.frames.state0.front.scores),
    ['construction','surface','shot','animation','reaction']);
  assert.equal(item.proof.frames.state0.front.scores.construction,null);
  assert.equal(item.proof.frames.state0.front.visibility,'unreviewed');
  assert.equal(item.proof.frames.state0.front.sha256,'a'.repeat(64));
  assert.equal(item.detail.animation.contact,null);
  assert.equal(item.proof.diagnostics.environment_coupling.result,'open');
  assert.equal(item.quality_profile,'fire');
  assert.deepEqual(Object.keys(item.quality_facets),
    ['fuel_geometry','flame_volume','ember_and_smoke','light_response','motion_variation']);
  assert.equal(item.quality_facets.flame_volume.score,null);
  assert.throws(()=>createReviewTemplate(manifest,records.slice(1)),/missing rendered proof/);
});
