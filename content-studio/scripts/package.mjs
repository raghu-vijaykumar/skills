// One file-hash approval contract for edited and code-rendered video packages.
import fs from 'node:fs';
import {validatePreflight} from './preflight.mjs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {parse} from 'yaml';
import {selectMaster} from '../skills/content-studio-video/animation/videogen/scripts/publish-youtube.mjs';

const OBJECT_REVIEW_MINIMUM = 4.5;
const SCENE_AXES = JSON.parse(fs.readFileSync(new URL(
  '../skills/content-studio-video/review/critique/references/3d-scene-axes.json', import.meta.url), 'utf8'));

export function readJson(file) { return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {}; }
export function sha256(file) {
  const digest = createHash('sha256');
  const fd = fs.openSync(file, 'r');
  try {
    const block = Buffer.alloc(1024 * 1024);
    let count;
    while ((count = fs.readSync(fd, block, 0, block.length, null)) > 0) digest.update(block.subarray(0, count));
  } finally { fs.closeSync(fd); }
  return digest.digest('hex');
}

function objectReviewKind(manifest, creative, authored = false) {
  const renderers = [creative.renderer, manifest.production?.renderer];
  if (renderers.includes('cinematic-film-skia')) return 'Cinematic';
  // Review authored Revise Labs animation regardless of running time or orientation.
  if (manifest.channel === 'revise-labs' &&
      (manifest.production?.kind === 'remotion' || renderers.includes('remotion'))) return 'Revise Labs animation';
  if (authored) return 'Authored animation';
  return null;
}

export function packageFiles(draft, id, {requireCurrentObjectReview = false, requireCurrentSceneReview = false} = {}) {
  const title = path.join(draft, 'title.txt');
  const description = path.join(draft, 'description.txt');
  const thumbnail = ['thumbnail.png', 'thumbnail.jpg', 'thumbnail.jpeg']
    .map((name) => path.join(draft, name)).find((file) => fs.existsSync(file));
  if (!fs.existsSync(title) || !fs.existsSync(description)) throw new Error('title.txt and description.txt are required');
  const master = selectMaster(draft, id);
  const videoYaml = path.join(draft, 'content', 'video.yaml');
  const caption = path.join(draft, 'instagram-caption.txt');
  const creative = path.join(draft, 'creative.json');
  const transcript = path.join(draft, 'transcript.json');
  const subtitles = path.join(draft, 'captions.srt');
  const review = {
    objectInventory: path.join(draft, 'research', 'object-inventory.json'),
    objectScores: path.join(draft, 'research', 'master-object-scores.json'),
    temporalAudit: path.join(draft, 'research', 'temporal-audit.json'),
    frameTrace: path.join(draft, '.content-studio', 'critique', 'master', 'frame-trace.json'),
  };
  const manifest = readJson(path.join(draft, 'draft.json'));
  const kind = manifest.production?.kind ?? (fs.existsSync(videoYaml) ? 'remotion' : 'edited');
  const reviewRequired = objectReviewKind(manifest, readJson(creative), requireCurrentObjectReview && kind === 'remotion');
  const sceneScores = path.join(draft, 'research', 'scene-master-report.json');
  return {title, description, ...(thumbnail ? {thumbnail} : {}), master,
    ...(reviewRequired ? Object.fromEntries(
      Object.entries(review).filter(([, file]) => fs.existsSync(file))) : {}),
    ...(requireCurrentSceneReview && fs.existsSync(sceneScores) ? {sceneScores} : {}),
    ...(fs.existsSync(creative) ? {creative} : {}),
    ...(fs.existsSync(transcript) ? {transcript} : {}),
    ...(fs.existsSync(subtitles) ? {subtitles} : {}),
    ...(fs.existsSync(videoYaml) ? {videoYaml} : {}),
    ...(fs.existsSync(caption) ? {caption} : {})};
}
export function fingerprint(files) {
  return Object.fromEntries(Object.entries(files).map(([key, file]) => [key, sha256(file)]));
}
export function validateSrt(file, durationSeconds = null) {
  const blocks = fs.readFileSync(file, 'utf8').trim().split(/\r?\n\s*\r?\n/);
  let previousEnd = -1;
  const clock = (value) => {
    const match = value.match(/^(\d{2}):(\d{2}):(\d{2}),(\d{3})$/);
    return match ? Number(match[1]) * 3600 + Number(match[2]) * 60 + Number(match[3]) + Number(match[4]) / 1000 : NaN;
  };
  if (!blocks.length) throw new Error('captions.srt is empty');
  for (const block of blocks) {
    const lines = block.split(/\r?\n/);
    const times = lines[1]?.match(/^(\S+) --> (\S+)$/);
    const start = clock(times?.[1] ?? '');
    const end = clock(times?.[2] ?? '');
    if (!/^\d+$/.test(lines[0] ?? '') || !Number.isFinite(start) || !Number.isFinite(end) ||
        start < previousEnd || end <= start || (durationSeconds && end > durationSeconds + 0.1) ||
        !lines.slice(2).join(' ').trim()) throw new Error('captions.srt has invalid timing or empty text');
    previousEnd = end;
  }
  return blocks.length;
}
export function validateDraftRecord(draft, files, options = {}) {
  const manifest = readJson(path.join(draft, 'draft.json'));
  const creative = readJson(path.join(draft, 'creative.json'));
  if (!files.creative || !creative.themeId || !creative.styleId || !creative.format ||
      !creative.renderer || !Array.isArray(creative.choices))
    throw new Error('creative.json needs themeId, styleId, format, renderer, and choices');
  const kind = manifest.production?.kind ?? (files.videoYaml ? 'remotion' : 'edited');
  if (!['edited', 'remotion'].includes(kind)) throw new Error('Unknown draft production kind');
  const reviewKind = objectReviewKind(manifest, creative, options.requireCurrentObjectReview && kind === 'remotion');
  const reviewedMaster = reviewKind ? validateObjectReview(files, creative.format, reviewKind, options) : null;
  if (options.requireCurrentSceneReview) {
    const details = files.objectInventory && readJson(files.objectInventory).detailed_reviews;
    const physical3d = Array.isArray(details) && details.some(({representation}) => representation === 'physical3d');
    if (physical3d || files.sceneScores) validateSceneReview(files, reviewedMaster);
  }
  if (kind === 'edited' && files.transcript) {
    const transcript = readJson(files.transcript);
    const noSpeech = transcript.speech === false;
    if (transcript.masterSha256 !== sha256(files.master) || !Array.isArray(transcript.segments) ||
        (noSpeech && transcript.segments.length) || (!noSpeech && !transcript.segments.length))
      throw new Error('Edited export transcript/captions do not match this master');
    if (!noSpeech) {
      if (!files.subtitles) throw new Error('Edited export needs captions.srt');
      validateSrt(files.subtitles, transcript.durationSeconds);
    }
  }
  return {kind, creative};
}

function validateSceneReview(files, reviewedMaster) {
  if (!files.sceneScores) throw new Error('Authored 3D video needs research/scene-master-report.json');
  const report = readJson(files.sceneScores);
  if (report.checkpoint !== 'master' || report.render_sha256 !== (reviewedMaster ?? sha256(files.master)))
    throw new Error('3D scene scores must match the exact master and its master checkpoint');
  const hasText = (value) => typeof value === 'string' && Boolean(value.trim());
  if (!Array.isArray(report.artifacts) || !Array.isArray(report.required_ids) || !report.required_ids.length ||
      !report.artifacts.every((row) => row && hasText(row.id)) || !report.required_ids.every(hasText))
    throw new Error('3D scene scores need a required review inventory and scored entries');
  const rows = new Map(report.artifacts.map((row) => [row.id, row]));
  const required = new Set(report.required_ids);
  const scenes = report.artifacts.filter((row) => Object.hasOwn(SCENE_AXES, row.kind));
  const kinds = new Set(scenes.map((row) => row.kind));
  if (rows.size !== report.artifacts.length || required.size !== report.required_ids.length ||
      !report.required_ids.every((id) => rows.has(id)) || !scenes.every(({id}) => required.has(id)) ||
      !['scene_environment', 'scene_object', 'scene_shot'].every((kind) => kinds.has(kind)))
    throw new Error('3D scene scores must cover the required inventory, including a setting, hero and shot');
  for (const row of scenes) {
    if (row.state !== 'scored' || row.status !== 'ready_for_review' || !hasText(row.evidence) ||
        row.blockers?.length || row.below_floor?.length || Object.keys(row.regression_targets ?? {}).length)
      throw new Error(`3D scene review has unresolved findings for ${row.id}`);
    const ratings = Object.entries(row.ratings ?? {});
    const exclusions = Object.entries(row.not_applicable_axes ?? {});
    const axes = SCENE_AXES[row.kind];
    const covered = new Set([...ratings, ...exclusions].map(([axis]) => axis));
    if (!ratings.length || ratings.length + exclusions.length !== axes.length ||
        !axes.every((axis) => covered.has(axis)) || !exclusions.every(([, reason]) => hasText(reason)) ||
        !ratings.every(([, rating]) => rating && typeof rating.score === 'number' && Number.isInteger(rating.score * 2) &&
          rating.score >= OBJECT_REVIEW_MINIMUM && rating.score <= 5 && hasText(rating.observation)))
      throw new Error(`3D scene review needs at least ${OBJECT_REVIEW_MINIMUM}/5 on every applicable axis for ${row.id}`);
  }
}

function validateObjectReview(files, format, kind, {requireCurrentObjectReview, approvedObjectScores}) {
  // The technical inspector and upload dry run cannot stand in for an object review.
  if (!files.objectInventory || !files.objectScores || !files.frameTrace)
    throw new Error(`${kind} video needs an object inventory, exact-master object scores, and a full frame trace`);
  const inventoryDocument = readJson(files.objectInventory);
  const inventory = inventoryDocument.ids;
  const scores = readJson(files.objectScores);
  const trace = readJson(files.frameTrace);
  const master = sha256(files.master);
  if (trace.inputs?.master?.sha256 !== master || !Number.isInteger(trace.decoded_frames?.master) ||
      trace.decoded_frames.master <= 0)
    throw new Error(`${kind} frame trace must cover the exact master`);
  if (scores.checkpoint?.stage !== 'master' || scores.checkpoint.render_sha256 !== master)
    throw new Error(`${kind} object scores must match the exact master`);
  if (!Array.isArray(inventory) || !inventory.length || !Array.isArray(scores.objects) ||
      scores.objects.length !== inventory.length || new Set(inventory).size !== inventory.length ||
      new Set(scores.objects.map(({id}) => id)).size !== inventory.length ||
      !scores.objects.every(({id}) => inventory.includes(id)))
    throw new Error(`${kind} object scores must cover the entire inventory`);
  if (scores.checkpoint.ready !== true || !Array.isArray(scores.checkpoint.open_ids) ||
      scores.checkpoint.open_ids.length || scores.objects.some(({status, regression_targets}) =>
        !['matched', 'better'].includes(status) || regression_targets))
    throw new Error(`${kind} object review has unresolved findings`);
  if (['long', 'landscape'].includes(format) && !(trace.inputs.master.video_seconds >= 240))
    throw new Error(`A long-form ${kind.toLowerCase()} video requires at least four minutes of picture`);
  const recordedMinimum = scores.checkpoint.minimum_axis_score;
  if (requireCurrentObjectReview || recordedMinimum !== undefined) {
    // Honor the former floor only when verifying the exact score file already approved with it.
    const minimum = recordedMinimum === 4 && approvedObjectScores === sha256(files.objectScores)
      ? 4 : OBJECT_REVIEW_MINIMUM;
    const meetsFloor = (scores, axes) => axes.every(axis => {
      const score = scores?.[axis];
      return typeof score === 'number' && Number.isInteger(score * 2) && score >= minimum && score <= 5;
    });
    if (recordedMinimum !== minimum || scores.objects.some(({reference, candidate}) =>
      !meetsFloor(candidate?.appearance, ['form', 'material', 'staging']) ||
      ((reference?.motion !== null || candidate?.motion !== null) &&
        !meetsFloor(candidate?.motion, ['mechanics', 'timing', 'continuity']))))
      throw new Error(`${kind} object review requires at least ${minimum}/5 on every applicable axis`);
  }
  if (requireCurrentObjectReview && !approvedObjectScores) {
    // New approvals require the component, shot and exact-master temporal gates.
    if (!inventoryDocument.require_detailed_reviews || inventoryDocument.inventory_complete !== true ||
        !inventoryDocument.temporal_review_required || scores.checkpoint.open_inventory ||
        !Array.isArray(inventoryDocument.detailed_reviews) ||
        new Set(inventoryDocument.detailed_reviews.map(({id}) => id)).size !== inventory.length ||
        !inventoryDocument.detailed_reviews.every(({id}) => inventory.includes(id)) ||
        scores.checkpoint.detailed_required !== true || scores.checkpoint.temporal_required !== true ||
        !scores.checkpoint.open_detailed || Object.keys(scores.checkpoint.open_detailed).length ||
        !Array.isArray(scores.checkpoint.open_temporal_frames) ||
        scores.checkpoint.open_temporal_frames.length)
      throw new Error(`${kind} needs resolved detailed part, view, action and temporal reviews`);
    if (!files.temporalAudit || readJson(files.temporalAudit).render_sha256 !== master)
      throw new Error(`${kind} needs a temporal scan of the exact master`);
  }
  return master;
}
export function validateChecklist(draft, phase = 'pre_publish') {
  if (!['pre_publish', 'all'].includes(phase)) throw new Error(`Unknown checklist phase: ${phase}`);
  const manifest = readJson(path.join(draft, 'draft.json'));
  const file = path.join(draft, 'lifecycle-checklist.json');
  if (!fs.existsSync(file)) {
    if (manifest.lifecycle === 'main')
      throw new Error('Main lifecycle draft requires lifecycle-checklist.json');
    return null;
  }
  let data;
  try {
    data = JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch {
    throw new Error('lifecycle-checklist.json is not valid JSON');
  }
  if (!Array.isArray(data.items) || !data.items.length)
    throw new Error('lifecycle-checklist.json has no items');
  const selected = phase === 'pre_publish'
    ? data.items.filter((item) => item.phase === 'pre_publish')
    : data.items;
  if (!selected.length) throw new Error(`lifecycle-checklist.json has no ${phase} items`);
  const failures = [];
  for (const item of selected) {
    const id = item.id ?? '?';
    if (item.status === 'done') {
      if (!(Array.isArray(item.evidence) && item.evidence.length) && !String(item.note ?? '').trim())
        failures.push(`${id}: done without evidence or note`);
    } else if (item.status === 'not_applicable') {
      if (!String(item.reason ?? '').trim()) failures.push(`${id}: not_applicable without reason`);
    } else if (item.status === 'deferred') {
      failures.push(`${id}: deferred`);
    } else {
      failures.push(`${id}: ${item.status ?? 'pending'}`);
    }
  }
  if (failures.length) throw new Error(`Lifecycle checklist incomplete: ${failures.join(', ')}`);
  return data;
}
export function approvePackage(draft, id, note) {
  if (!note?.trim()) throw new Error('Approval note is required after human review');
  const options = {requireCurrentObjectReview: true, requireCurrentSceneReview: true};
  const files = packageFiles(draft, id, options);
  if (!files.thumbnail) throw new Error('An approved thumbnail is required');
  validateDraftRecord(draft, files, options);
  validateChecklist(draft, 'pre_publish');
  validatePreflight(draft, 'complete', files.master);
  const approval = {approvedAt: new Date().toISOString(), note: note.trim(), files: fingerprint(files)};
  fs.writeFileSync(path.join(draft, 'package-approval.json'), JSON.stringify(approval, null, 2) + '\n');
  return approval;
}
export function verifyPackage(draft, id) {
  const approved = readJson(path.join(draft, 'package-approval.json'));
  if (!approved.approvedAt || !approved.files) throw new Error('Human-reviewed package approval is missing');
  // Preserve the original inputs of approvals issued before the shared gate.
  const options = {
    requireCurrentObjectReview: Boolean(approved.files.objectScores) &&
      Boolean(readJson(path.join(draft, 'research', 'master-object-scores.json')).checkpoint?.minimum_axis_score),
    requireCurrentSceneReview: Boolean(approved.files.sceneScores),
  };
  const files = packageFiles(draft, id, options);
  validateDraftRecord(draft, files, {...options, approvedObjectScores: approved.files.objectScores});
  validateChecklist(draft, 'pre_publish');
  validatePreflight(draft, 'complete', files.master);
  const current = fingerprint(files);
  for (const [name, hash] of Object.entries(current)) {
    if (approved.files[name] !== hash) throw new Error(`${name} changed since package approval`);
  }
  for (const name of Object.keys(approved.files)) {
    if (!current[name]) throw new Error(`${name} disappeared since package approval`);
  }
  return {files, approval: approved};
}
export function itemFromDraft(draft, id) {
  const files = packageFiles(draft, id);
  const title = fs.readFileSync(files.title, 'utf8').trim();
  const description = fs.readFileSync(files.description, 'utf8').trimEnd();
  const videoYaml = path.join(draft, 'content', 'video.yaml');
  const authored = fs.existsSync(videoYaml) ? parse(fs.readFileSync(videoYaml, 'utf8')) : {};
  const manifest = readJson(path.join(draft, 'draft.json'));
  return {dir: draft, compositionId: authored.video?.compositionId ?? null,
    kind: manifest.production?.kind ?? (authored.video?.compositionId ? 'remotion' : 'edited'),
    value: {...authored, video: {...authored.video, id, title, description},
      publishing: {...authored.publishing,
        youtube: {...authored.publishing?.youtube, title, description},
        instagram: {...authored.publishing?.instagram,
          caption: fs.existsSync(path.join(draft, 'instagram-caption.txt')) ?
            fs.readFileSync(path.join(draft, 'instagram-caption.txt'), 'utf8').trim() :
            authored.publishing?.instagram?.caption || description}}}};
}
