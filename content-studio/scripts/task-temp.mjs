import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

// The caller owns this one allocation. Never clean a path supplied by a project.
export function taskTemp(task) {
  if (!/^[a-zA-Z0-9_-]{1,64}$/.test(task)) throw new Error('Invalid task name');
  const base = fs.realpathSync(process.env.TEMP || os.tmpdir());
  const parent = path.join(base, 'content-studio', 'task-' + task);
  fs.mkdirSync(parent, {recursive: true});
  if (fs.realpathSync(parent) !== parent) throw new Error('Unexpected link in task path');
  const dir = fs.mkdtempSync(path.join(parent, 'run-'));
  const env = {...process.env, TEMP: dir, TMP: dir, TMPDIR: dir, PYTHONDONTWRITEBYTECODE: '1'};
  return {dir, env, cleanup() {
    if (fs.realpathSync(dir) !== dir) throw new Error('Task path changed during use');
    fs.rmSync(dir, {recursive: true, maxRetries: 4, retryDelay: 150});
  }};
}
