"""Hash-bound episode task planning. No synthesis, export or remote submissions."""
from check_status import exit_code, plan_status, run_cli
import argparse, hashlib, json, os, tempfile
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''): h.update(block)
    return h.hexdigest()


def canonical(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def read(path): return json.loads(Path(path).read_text())


def write(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix='.' + path.name)
    try:
        with os.fdopen(fd, 'w') as f:
            json.dump(value, f, ensure_ascii=False, indent=2); f.write('\n')
        os.replace(temp, path)
    finally:
        if os.path.exists(temp): os.unlink(temp)


def resolve(root, path):
    p = Path(path)
    return p if p.is_absolute() else Path(root) / p


def fingerprints(root, files, allow_optional=False):
    result = {}; missing = []
    for key, path in files.items():
        spec = path if isinstance(path, dict) else {'path': path}
        p = resolve(root, spec['path'])
        if not p.is_file():
            if allow_optional and spec.get('optional') and not p.exists(): result[key]=canonical({'absent':True})
            else: missing.append(str(p))
            continue
        if 'select' in spec:
            data = read(p)
            try:
                for part in spec['select']: data = data[int(part)] if isinstance(data,list) else data[part]
            except (KeyError, IndexError, ValueError, TypeError):
                missing.append(str(p) + '#' + str(spec['select'])); continue
            result[key] = canonical(data)
        else: result[key] = digest(p)
    return result, missing


def validate(manifest):
    if not manifest.get('project_id'): raise ValueError('project_id required')
    tasks = manifest['tasks']; ids = [t['id'] for t in tasks]
    if len(ids) != len(set(ids)): raise ValueError('duplicate task id')
    seen = set(); visiting = set(); byid = {t['id']: t for t in tasks}
    def visit(i):
        if i in visiting: raise ValueError('dependency cycle: ' + i)
        if i in seen: return
        if i not in byid: raise ValueError('missing dependency: ' + i)
        visiting.add(i)
        for d in byid[i].get('depends_on', []): visit(d)
        visiting.remove(i); seen.add(i)
    for i in ids: visit(i)
    return byid


def plan(manifest, root):
    tasks = validate(manifest); cache = {}
    def inspect(i):
        if i in cache: return cache[i]
        t = tasks[i]; deps = [inspect(d) for d in t.get('depends_on', [])]
        inputs, missing = fingerprints(root, t.get('inputs', {}), allow_optional=True)
        outputs, absent = fingerprints(root, t.get('outputs', {}))
        checks, missing_checks = fingerprints(root, t.get('checks', {}))
        signature = canonical({'project': manifest['project_id'], 'task': i, 'inputs': inputs,
                               'settings': t.get('settings', {}), 'dependencies': {d['id']: {'signature': d['signature'], 'outputs': d['outputs']} for d in deps}})
        reasons = []; approval = t.get('approval')
        if missing: reasons.append('missing_inputs')
        if any(d['action'] != 'reuse' for d in deps): reasons.append('upstream_not_ready')
        if t.get('requires_approval') and (not approval or approval.get('signature') != signature or approval.get('status') != 'approved' or not approval.get('record')):
            reasons.append('approval_required')
        saved = t.get('completed', {})
        reusable = bool(outputs) and not absent and not missing_checks and bool(checks) and saved.get('signature') == signature and saved.get('outputs') == outputs and saved.get('checks') == checks and saved.get('status') == 'checked'
        job = t.get('job_dir'); recovery = None
        if job:
            folder = resolve(root, job)
            if (folder/'submission.json').exists():
                recovery = read(folder/'submission.json').get('prompt_id')
                if not recovery: reasons.append('ambiguous_submission')
            elif (folder/'submission-intent.json').exists(): reasons.append('ambiguous_submission')
        if reasons: action = 'blocked'
        elif reusable: action = 'reuse'
        elif recovery:
            action = 'inspect_existing_job'
            # A job ID never grants permission to collect it into changed inputs.
            if t.get('job_signature') != signature: reasons.append('job_inputs_unverified')
        else: action = 'needs_work'
        cache[i] = {'id': i, 'kind': t.get('kind'), 'signature': signature, 'action': action,
                    'reasons': reasons, 'missing': missing + absent + missing_checks,
                    'prompt_id': recovery, 'inputs': inputs, 'outputs': outputs, 'checks': checks}
        return cache[i]
    return {'project_id': manifest['project_id'], 'mode': 'dry_run_no_generation', 'tasks': [inspect(i) for i in tasks], 'status':plan_status([inspect(i) for i in tasks])}


def checkpoint(manifest, root, task_id):
    """Record checked outputs only when a version-bound check receipt exists."""
    rows = {x['id']: x for x in plan(manifest, root)['tasks']}; row = rows[task_id]
    task = next(t for t in manifest['tasks'] if t['id'] == task_id)
    if row['action'] == 'blocked' or row['reasons'] or row['missing'] or not row['outputs'] or not row['checks']:
        raise ValueError('task has missing inputs, checks, outputs, approval or dependencies')
    for path in task['checks'].values():
        check = read(resolve(root, path))
        if check.get('status') != 'pass' or check.get('task_signature') != row['signature'] or check.get('outputs') != row['outputs']:
            raise ValueError('check receipt does not match current task and outputs')
    task['completed'] = {'status': 'checked', 'signature': row['signature'], 'outputs': row['outputs'], 'checks': row['checks']}
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('command', choices=['plan', 'checkpoint'])
    p.add_argument('manifest', type=Path); p.add_argument('--root', type=Path); p.add_argument('--task'); p.add_argument('--out', type=Path)
    a = p.parse_args(); m = read(a.manifest); root = a.root or a.manifest.parent
    if a.command == 'checkpoint':
        if not a.task: p.error('--task required')
        write(a.manifest, checkpoint(m, root, a.task))
    result = plan(m, root)
    if a.out: write(a.out, result)
    else: print(json.dumps(result, ensure_ascii=False, indent=2))
    return exit_code(result['status'])

if __name__ == '__main__': raise SystemExit(run_cli(main))
