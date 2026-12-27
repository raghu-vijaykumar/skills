// Editorial judgement belongs to the skill. Keep ranking, retries and evidence deterministic.
import fs from 'node:fs';
import path from 'node:path';
import {randomUUID} from 'node:crypto';

const read = file => JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
const present = value => typeof value === 'string' && value.trim().length > 0;
const score = n => Number.isInteger(n) && n >= 0 && n <= 5 ? n : 0;
const day = 86400000;
const clean = value => value.trim().toLowerCase().replace(/\s+/g, ' ');

function identity(item) {
  const url = new URL(item.url);
  if (url.protocol !== 'https:' || !/(^|\.)linkedin\.com$/i.test(url.hostname) || url.username || url.password)
    throw new Error('Use a direct HTTPS LinkedIn link');
  // A feed URL and a shared post slug often identify the same activity.
  const route = decodeURIComponent(url.pathname);
  const id = route.match(/activity[:-](\d+)/i)?.[1];
  return (id || clean(route.replace(/\/$/, ''))) + ':' + (item.commentId || url.searchParams.get('commentUrn') || '');
}

// Compare typical visible interactions per post, so a single viral outlier
// does not dominate an author's history. Never substitute follower counts.
function engagement(item) {
  const samples = new Map();
  const valid = n => Number.isSafeInteger(n) && n >= 0;
  for (const post of [item, ...(item.authorPosts ?? [])]) {
    if (!valid(post.comments) || !valid(post.reactions)) continue;
    const key = identity({url:post.url}).split(':')[0];
    if (!samples.has(key)) samples.set(key, post.comments + post.reactions);
    if (samples.size === 5) break;
  }
  const values = [...samples.values()].sort((a,b) => a-b);
  const n = values.length;
  const median = n ? (values[Math.floor((n-1)/2)] + values[Math.floor(n/2)]) / 2 : null;
  return {interactions:median, sampledPosts:n};
}

function byEngagement(a,b) {
  return (b.interactions ?? -1) - (a.interactions ?? -1) ||
    b.relevance - a.relevance || b.rank - a.rank || Number(b.fresh) - Number(a.fresh);
}

// A requested 24-hour leaderboard measures the post itself, never the
// author's median. Pool all topics before taking ten and keep cold starts out.
export function shortlist(items, history, now, mode = 'author') {
  if (!['author','top24'].includes(mode)) throw new Error('Unknown scan mode');
  const strict = mode === 'top24';
  const seen = new Set(history.map(identity));
  const candidates = [];
  for (const item of items) {
    // Language describes the original post, independent of UI locale or draft.
    if (!/^(english|en(?:-[a-z]{2})?)$/i.test(String(item.language ?? '').trim())) continue;
    const key = identity(item);
    if (strict && (item.commentId || item.action !== 'comment' || !present(item.author) ||
        !present(item.topic) || !present(item.draft))) continue;
    // Opt in only for corroborated post links. A parent ID cannot date a reply.
    const id = key.match(/^(\d{19}):$/)?.[1];
    const derived = item.publishedAt == null && item.dateSource === 'activity-id' &&
      item.action !== 'reply' && id && present(item.dateEvidence);
    const publishedAt = derived ? new Date(Number(BigInt(id) >> 22n)).toISOString() : item.publishedAt;
    const age = now - Date.parse(publishedAt);
    const active = now - Date.parse(item.lastActivityAt);
    if (strict && !(age >= 0 && age < day)) continue;
    const fresh = age >= 0 && age <= 2 * day;
    // Any visible comment on a week-old or newer post is itself inside the window.
    const bounded = item.lastActivityAt == null && age <= 7 * day && present(item.commentEvidence);
    const dated = active >= 0 && active <= 7 * day && active <= age;
    const recent = age > 2 * day && age <= 30 * day && (bounded || dated);
    if (seen.has(key) || !(fresh || recent) || score(item.relevance) < 4 || score(item.value) < 4) continue;
    if (!['comment','reply','react','follow','connect','message'].includes(item.action) ||
        ![item.reason, item.context, item.source].every(present)) continue;
    if (!['react','follow'].includes(item.action) && !present(item.draft)) continue;
    const counts = engagement(strict ? {...item,authorPosts:[]} : item);
    if (strict && counts.interactions === null) continue;
    candidates.push({...item, ...counts, publishedAt, fresh, rank: item.relevance + item.value + score(item.discussion)});
  }
  const selected = [];
  for (const item of candidates.sort((a,b) => Number(b.fresh) - Number(a.fresh) || byEngagement(a,b))) {
    if (selected.length >= 10 || (!item.fresh && selected.length >= 5)) break;
    const key = identity(item);
    if (!seen.has(key)) selected.push(item);
    seen.add(key);
  }
  return selected.sort(byEngagement);
}

function lineup(items, history, run) {
  const seen = new Set(history.map(i => clean(i.topic)));
  const selected = [];
  for (const item of items.map(i => ({...i, rank: score(i.depth) + score(i.evidence) + 2 * score(i.discussion)}))
    .sort((a,b) => b.rank - a.rank || score(b.growth) - score(a.growth))) {
    if (![item.topic,item.angle,item.source].every(present) || score(item.evidence) < 3 ||
        !score(item.depth) || !score(item.discussion) || seen.has(clean(item.topic))) continue;
    seen.add(clean(item.topic));
    selected.push({...item, id: run + '-' + (selected.length + 1)});
    if (selected.length === 3) return selected;
  }
  throw new Error('Research more distinct, supported topics before reserving a weekly batch');
}

function insights(items) {
  // A missing observation must never turn into a measured zero.
  return items.map(i => {
    if (![i.source,i.period,i.topic,i.format,i.url,i.observedAt].every(present)) throw new Error('Missing analytics provenance');
    const metric = key => Number.isSafeInteger(i[key]) && i[key] >= 0 ? i[key] : null;
    return {...i, substantive: present(i.discussionEvidence) ? metric('substantive') : null,
      impressions: metric('impressions'), followers: metric('followers'), reactions: metric('reactions')};
  }).sort((a,b) => (b.substantive ?? -1) - (a.substantive ?? -1) ||
    (b.followers ?? -1) - (a.followers ?? -1) || (b.impressions ?? -1) - (a.impressions ?? -1));
}

export function record(workspace, kind, run, input, now = Date.now()) {
  const root = path.join(workspace, 'presence');
  fs.mkdirSync(root, {recursive:true});
  const file = path.join(root, 'history.json');
  const load = () => fs.existsSync(file) ? read(file) : [];
  if (kind === 'history') return load();
  if (!['scan','week','analytics','note'].includes(kind) || !/^[a-z0-9][a-z0-9-]{0,79}$/.test(run || ''))
    throw new Error('Use history or scan|week|analytics|note --run <slug> --input <json>');
  // Serialize only the short local transaction, never research or network I/O.
  const lock = file + '.lock';
  const tmp = file + '.' + randomUUID();
  fs.writeFileSync(lock, String(process.pid), {flag:'wx'});
  try {
    const records = load();
    const prior = records.find(r => r.kind === kind && r.run === run);
    if (prior) return prior;
    const data = read(input);
    if (!Array.isArray(data.items)) throw new Error('Input must have items');
    const previous = records.filter(r => r.kind === kind).flatMap(r => r.items);
    const items = kind === 'scan' ? shortlist(data.items, previous, now, data.mode) :
      kind === 'week' ? lineup(data.items, previous, run) :
      kind === 'analytics' ? insights(data.items) : data.items;
    const result = {kind, run, at:new Date(now).toISOString(), summary:data.summary ?? '', items};
    if (kind === 'scan' && data.mode === 'top24') {
      result.mode = data.mode;
      result.topics = [...new Set((data.topics ?? []).filter(present).map(clean))];
      result.candidates = data.items.length;
    }
    fs.writeFileSync(tmp, JSON.stringify([...records,result], null, 2) + '\n');
    fs.renameSync(tmp, file);
    return result;
  } finally {
    fs.rmSync(tmp, {force:true});
    fs.unlinkSync(lock);
  }
}

// Read-only adapter. Never send credentials to user-provided URLs or follow redirects.
export async function observe(workspace, urn, request = fetch) {
  const match = /^urn:li:(share|ugcPost):\d+$/.exec(urn);
  if (!match) throw new Error('Supply a share or ugcPost URN');
  const result = {urn, observedAt:new Date().toISOString(), comments:null, metrics:{}, gaps:[]};
  const tokenPath = ['linkedin-read-token.json','linkedin-token.json']
    .map(name => path.join(workspace,'secrets',name)).find(p => fs.existsSync(p));
  const token = tokenPath ? read(tokenPath) : {};
  const scopes = new Set((token.scope || '').split(/[ ,]+/));
  async function get(scope, endpoint) {
    if (!token.accessToken || !(Date.parse(token.expiresAt) > Date.now()) || !scopes.has(scope)) {
      if (!result.gaps.includes(scope)) result.gaps.push(scope);
      return null;
    }
    try {
      const response = await request('https://api.linkedin.com/rest/' + endpoint, {
        method:'GET', redirect:'error', signal:AbortSignal.timeout(12000),
        headers:{Authorization:'Bearer ' + token.accessToken, 'X-Restli-Protocol-Version':'2.0.0',
          'Linkedin-Version':process.env.CONTENT_STUDIO_LINKEDIN_API_VERSION || '202610'}});
      if (!response.ok) { result.gaps.push(scope + ' HTTP ' + response.status); return null; }
      const body = await response.json();
      if (!Array.isArray(body.elements)) throw new Error('Unexpected response');
      return body.elements;
    } catch { result.gaps.push(scope + ' read failed'); return null; }
  }
  const id = encodeURIComponent(urn);
  const comments = await get('r_member_social_feed', 'socialActions/' + id + '/comments?count=50');
  result.comments = comments?.map(c => ({id:c.id, text:c.message?.text, time:c.created?.time})) ?? null;
  result.commentWindow = 'First page only, up to 50';
  for (const metric of ['IMPRESSION','REACTION','COMMENT','FOLLOWER_GAINED_FROM_CONTENT','PROFILE_VIEW_FROM_CONTENT']) {
    const rows = await get('r_member_postAnalytics', 'memberCreatorPostAnalytics?q=entity&entity=(' +
      match[1] + ':' + id + ')&queryType=' + metric + '&aggregation=TOTAL');
    result.metrics[metric] = rows?.[0]?.count ?? null;
  }
  return result;
}
