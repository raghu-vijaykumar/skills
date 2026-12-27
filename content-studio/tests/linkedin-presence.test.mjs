import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {taskTemp} from '../scripts/task-temp.mjs';
import {observe,record,shortlist} from '../scripts/linkedin-presence.mjs';

const now = Date.parse('2026-12-20T10:00Z');
const item = {language:'English', url:'https://www.linkedin.com/posts/abc-activity-123-x', source:'sample',
  reason:'Explains the tradeoff', context:'Queue backpressure', action:'comment', draft:'What is your queue limit?',
  relevance:5, value:4, discussion:4, publishedAt:'2026-12-20T02:00Z'};
function setup(t) {
  const temp = taskTemp('presence');
  t.after(temp.cleanup);
  const input = path.join(temp.dir,'input.json');
  return {root:temp.dir, run(kind,id,items) {
    fs.writeFileSync(input, JSON.stringify({items}));
    return record(temp.dir,kind,id,input,now);
  }};
}

test('fresh first, deduplicated activity links, active fallback and quality floor', t => {
  const {run} = setup(t);
  const old = {...item,url:'https://linkedin.com/posts/older',publishedAt:'2026-12-01',lastActivityAt:'2026-12-19'};
  const same = {...item,url:'https://linkedin.com/feed/update/urn:li:activity:123/?tracking=abc'};
  const first = run('scan','daily',[old,item,same,{...old,url:old.url+'2',draft:''},
    {...old,url:old.url+'3',value:3},{...old,url:old.url+'4',lastActivityAt:null}]);
  assert.deepEqual(first.items.map(i=>i.url),[item.url,old.url]);
  assert.deepEqual(run('scan','daily',[]),first);
  assert.equal(run('scan','manual',[same]).items.length,0);
  assert.equal(shortlist(Array.from({length:12},(_,n)=>({...item,url:old.url+n})),[],now).length,10);
  assert.equal(run('scan','reply',[{...item,action:'reply',commentId:'c1'}]).items.length,1);
});

test('weekly reservations survive retries and cannot be overwritten by notes or concurrent writers', t => {
  const {root,run} = setup(t);
  const ideas = ['a','b','c'].map(topic=>({topic,angle:topic,source:'paper',depth:4,evidence:5,discussion:4}));
  assert.throws(()=>run('week','weekly',ideas.slice(1)),/Research/);
  const batch = run('week','weekly',ideas);
  assert.equal(new Set(batch.items.map(i=>i.id)).size,3);
  run('note','extra',[{topic:'separate post'}]);
  assert.deepEqual(run('week','weekly',[]),batch);
  fs.writeFileSync(path.join(root,'presence','history.json.lock'),'busy');
  assert.throws(()=>run('note','race',[]),/EEXIST/);
  assert.equal(record(root,'history').length,2);
});

test('discussion evidence outranks reach and missing evidence remains unknown', t => {
  const {run} = setup(t);
  const row = {topic:'infra',source:'export',period:'week',format:'text',observedAt:'2026-12-19',url:item.url};
  const {items} = run('analytics','sample',[{...row,impressions:20000,substantive:50},
    {...row,impressions:100,substantive:3,discussionEvidence:'three design questions'}]);
  assert.equal(items[0].impressions,100);
  assert.equal(items[1].substantive,null);
  assert.equal(items[0].followers,null);
  assert.deepEqual(run('analytics','empty',[]).items,[]);
});

test('observations require separate scopes and only GET known posts', async t => {
  const {root} = setup(t);
  const urn = 'urn:li:share:123';
  const calls = [];
  const request = async (url,opts) => {
    calls.push([url,opts.method]);
    return {ok:true,json:async()=>({elements:[{count:0,id:1,message:{text:'Question'}}]})};
  };
  assert.equal((await observe(root,urn,request)).comments,null);
  assert.equal(calls.length,0);
  fs.mkdirSync(path.join(root,'secrets'));
  const token = scope => fs.writeFileSync(path.join(root,'secrets','linkedin-read-token.json'),
    JSON.stringify({accessToken:'fixture',expiresAt:'2099-01-01',scope}));
  token('r_member_social_feed');
  assert.equal((await observe(root,urn,request)).comments[0].text,'Question');
  assert.equal(calls.length,1);
  token('r_member_postAnalytics');
  assert.equal((await observe(root,urn,request)).metrics.IMPRESSION,0);
  assert.equal(calls.length,6);
  assert.ok(calls.every(([url,method])=>url.startsWith('https://api.linkedin.com/rest/') && method==='GET'));
  assert.equal((await observe(root,urn,async()=>({ok:false,status:403}))).metrics.COMMENT,null);
  await assert.rejects(observe(root,'https://invalid.example',request),/URN/);
});

test('a visible comment bounds recency only when the parent itself is within one week', () => {
  const post = {...item, url:'https://cn.linkedin.com/posts/example-activity-7541675213193793536-test',
    publishedAt:null, dateSource:'activity-id', dateEvidence:'Public result dated two days ago',
    commentEvidence:'Discussion about latency budgets'};
  const instant = Date.parse('2026-12-26T15:16Z');
  const [result] = shortlist([post],[],instant);
  assert.equal(result.publishedAt,'2026-12-24T01:24:48.375Z');
  assert.equal(result.fresh,false);
  assert.equal(result.lastActivityAt,undefined);
  assert.equal(shortlist([post],[],instant+5*86400000).length,0);
  for (const overrides of [{dateEvidence:''},{commentEvidence:''},{action:'reply'},{lastActivityAt:'2099-01-01'}])
    assert.deepEqual(shortlist([{...post,...overrides}],[],instant),[]);
});

test('English originals only, ranked by author interactions then relevance', () => {
  const post = (name,reactions,comments=2) => ({...item,url:'https://www.linkedin.com/posts/'+name,reactions,comments});
  const regular = {...post('regular',1), relevance:4, authorPosts:[post('other',80),post('other',80),post('third',200)]};
  const results = shortlist([post('unknown',null),post('topic',30),
    {...post('tie',30),relevance:4},regular,{...post('popular',500),language:'German'},
    {...post('unknown-language',999),language:undefined},{...post('off-topic',800),relevance:2},
    {...post('active',110),language:'en-US',publishedAt:'2026-12-17',commentEvidence:'Follow-up question'}],[],now);
  assert.deepEqual(results.map(i=>i.interactions),[112,82,32,32,null]);
  assert.deepEqual(shortlist([post('unknown',null),post('zero',0,0)],[],now).map(i=>i.interactions),[0,null]);
  assert.equal(results[1].sampledPosts,3);
  assert.equal(results[2].relevance,5);
});

test('top24 pools before truncation and excludes old, duplicate and unmeasured posts', () => {
  const posts = Array.from({length:12},(_,n)=>({...item,topic:'Inference '+n,author:'A',
    url:'https://www.linkedin.com/posts/post-'+n, comments:n, reactions:1}));
  const first = posts[0];
  const bad = {...first,url:'https://www.linkedin.com/posts/high',reactions:900};
  const result = shortlist([...posts,posts[11],{...bad,publishedAt:'2026-12-19T10:00Z'},
    {...bad,language:'Dutch'}, {...bad,comments:null}, {...bad,action:'reply'},
    {...first,authorPosts:[bad]}], [posts[10]], now, 'top24');
  assert.deepEqual(result.map(i=>i.interactions),[12,10,9,8,7,6,5,4,3,2]);
  assert.throws(()=>shortlist([],[],now,'typo'),/Unknown/);
});
