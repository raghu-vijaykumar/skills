import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {taskTemp} from '../scripts/task-temp.mjs';

const runner = fileURLToPath(new URL('../skills/content-studio-video/shared/task_temp.py', import.meta.url));

test('two concurrent runs cannot clean each other or use a path as a task name', (t) => {
  assert.throws(() => taskTemp('../outside'));
  const first = taskTemp('test');
  const second = taskTemp('test');
  t.after(() => second.cleanup());
  assert.notEqual(first.dir, second.dir);
  fs.writeFileSync(path.join(first.dir, 'frame.jpg'), 'test');
  first.cleanup();
  assert.equal(fs.existsSync(first.dir), false);
  assert.ok(fs.existsSync(second.dir));
});

for (const status of [0, 7]) {
  test(`task runner cleans only disposable output on exit ${status}`, (t) => {
    const parent = taskTemp('test');
    t.after(() => parent.cleanup());
    const keep = path.join(parent.dir, 'deliverable.txt');
    // Run a real child with a space in its path and keep its output outside the run.
    const child = `import os, sys, tempfile
from pathlib import Path
work = Path(sys.argv[1])
assert all(Path(os.environ[key]) == work.parent for key in ('TEMP', 'TMP', 'TMPDIR'))
assert Path(tempfile.gettempdir()) == work.parent
work.mkdir()
(work / 'frame.jpg').write_text('scratch')
Path(sys.argv[2]).write_text(str(work.parent))
sys.exit(${status})`;
    const result = spawnSync('python', [runner, 'test', '--', 'python', '-c', child,
      '{temp}/review frames', keep], {env: parent.env, encoding: 'utf8'});
    assert.equal(result.status, status, result.stderr);
    const work = fs.readFileSync(keep, 'utf8');
    assert.ok(work.startsWith(parent.dir + path.sep));
    assert.equal(fs.existsSync(work), false);
  });
}
