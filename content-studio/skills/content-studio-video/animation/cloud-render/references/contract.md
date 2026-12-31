# Windows Colab T4 contract

## Before spending

Use [CLI version 0.8.1](https://pypi.org/project/google-colab-cli/0.8.1/) through native Windows with Pillow. Authentication is interactive outside the runner. Only the CLI submits jobs. Neither WSL nor a notebook browser is used. An active account balance cannot establish its origin, subscription terms or T4 capacity. Google describes [resource limits and free-tier fallback](https://research.google.com/colaboratory/intl/en-GB/faq.html). Never enable purchases. Do not assert an unverified personal billing setting.

In the approved S02A step set `cloud` to a record containing these fields.

- `character` is the approved cast key. `sheet` is a local path with `sha256` matching an approved body reference. Require an RGBA PNG grid three square cells across and two down, each 384–2048 pixels. Include all six views, consistent scale, transparent margins and the same neutral stance. Verify orientation against the model convention.
- `layout` is `["front","left","back","right","three-left","three-right"]`. Keep both three-quarter views for independent checks. `review` and `review_sha256` identify the scored JSON. Its `sheet` is the image hash. Each entry of `views` uses its layout key and contains one record per static identity axis, custom feature and wrist, thumb, digits, foot, pose and framing criterion. Each needs a location, observation, status verified and score 4.5–5. Only hidden facial details in back view may use status hidden with a reason. These checks supplement the required human S01I decision.
- `gpu` must be T4. Set `upload_authorized` to true only after permission for this exact sheet. Pin `job_sha256` to the installed hunyuan_job.py. Set `transfer` to drive or direct. Specify `seconds` from a conservative complete-job estimate, including setup, loading, inference, previews and transfer. This timeout protects against runaway compute.
- `allowance` contains gpu, reviewer, balance, included, max_hourly, expires (Unix seconds within one day), evidence (local relative path), sha256, included_only and no_paid_overage. The two flags require verified evidence. Set free only for a verified zero rate. Bound the entire job plus 180 seconds for cleanup at the maximum hourly rate within the lesser of the reviewed included units and live balance. There is no five-unit cutoff. A rate mismatch aborts before uploading the sheet. The CLI reports rounded account totals only. Record balance changes as observed deltas, never guaranteed final billing.

## Transfer and release

Drive mode needs google-auth, requests and local application default credentials with Drive file access. Run `python -B scripts/colab_render.py drive-check`. Use a dedicated OAuth desktop client with drive.file scope if required. No service account secret, user access token or refresh token is sent to the VM. Only the temporary single-file [resumable upload URL](https://developers.google.com/workspace/drive/api/guides/manage-uploads) is transmitted. Treat it as secret. The private ZIP is named after the random lease. No sharing permissions are created. The job checks size and Drive checksum. On confirmation release the T4 immediately, verify its absence and read final usage before downloading. If the remote upload fails, recover the same bundle via CLI before stopping. Direct mode always transfers the archive first. Neither mode retries inference.

The durable draft path is `.content-studio/cloud-render/PLAN_SHA256/`. Keep lease.json, result.zip, model.glb, body.png and faces.png. Verify the Drive ID, application property and hash, then the exact archive member list and individual hashes. If Drive download fails after release, repeat the same run command for local recovery. A hard kill may prevent cleanup. Use the release command and inspect active sessions. Never infer ownership of an unlabeled assignment.

## Scope and validation

The [Hunyuan3D-2mv](https://huggingface.co/tencent/Hunyuan3D-2mv) shape job pins the code, model revision and safe weight digest. Check the model license and territory before use. The output is an unrigged, untextured candidate. Review the GLB and projections independently. Blank, misaligned or clipped projections require camera correction before likeness scoring. Record defects per axis and view. Correct the smallest affected element, compare matched views, reject regressions and escalate after the approved budget. Do not auto-submit a second job.

The installed CLI, local files and preflight can be checked without allocation. Offline lifecycle tests simulate the server. They do not establish GPU availability, remote library compatibility, model quality, actual run time, Drive authorization or real credit consumption.
