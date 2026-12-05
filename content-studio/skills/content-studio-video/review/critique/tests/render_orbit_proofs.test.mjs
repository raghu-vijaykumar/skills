import assert from 'node:assert/strict';
import test from 'node:test';
import {directions,validateManifest} from '../scripts/render_orbit_proofs.mjs';

test('requires all angles and five states for a moving authored asset',()=>{
  assert.deepEqual(Object.keys(directions),['front','right','back','left','above','below']);
  const asset={id:'boat',target:[0,1,0],distance:6,states:[
    {name:'rest',seconds:0},{name:'onset',seconds:1},{name:'contact',seconds:2},
    {name:'maximum',seconds:3},{name:'settled',seconds:4},
  ]};
  assert.equal(validateManifest({assets:[asset]}).assets.length,1);
  assert.throws(()=>validateManifest({assets:[{...asset,states:asset.states.slice(0,4)}]}),/five|rest/);
});

test('rejects duplicate asset and state IDs',()=>{
  const asset={id:'wheel',target:[0,0,0],distance:3,static:true,states:[{name:'held',seconds:1}]};
  assert.throws(()=>validateManifest({assets:[asset,asset]}),/unique/);
  assert.throws(()=>validateManifest({assets:[{...asset,static:false,states:Array(5).fill(asset.states[0])}]}),/state names/);
});
