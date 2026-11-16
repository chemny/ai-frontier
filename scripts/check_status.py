"""CLI check results: 0 passed, 2 blocked/invalid, 3 pending/review. No work is started."""
def exit_code(status):
    if status in ('pass','passed','ready','complete'): return 0
    if status in ('pending_human_review','not_executed','needs_review','signal_checked_listening_required'): return 3
    return 2

def plan_status(tasks):
    if not tasks: return 'needs_work'
    for task in tasks:
        if task['action']=='needs_work' or 'missing_inputs' in task.get('reasons',[]): return 'needs_work'
    if any(t['action']!='reuse' for t in tasks): return 'needs_review'
    return 'pass'

def run_cli(main):
    import json
    try:
        return main()
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print(json.dumps({'status':'needs_work','error':str(exc)},ensure_ascii=False))
        return 2
