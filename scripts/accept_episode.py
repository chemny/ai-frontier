"""Aggregate version-bound evidence by production stage. Never publishes or renders."""
from check_status import exit_code, plan_status, run_cli
import argparse
from pathlib import Path
from pipeline_state import read, write, fingerprints, canonical, resolve, digest

STAGES = {
 'content': {'structure':'automatic','facts':'human','narration_style':'human'},
 'voice': {'completeness':'automatic','signal':'automatic','listening':'human','voice_acceptance':'user'},
 'media': {'media_technical':'automatic','selection':'automatic','source_visual':'human'},
 'workbench': {'timeline':'automatic','subtitle_coverage':'automatic','layout':'automatic','audio_provenance':'automatic','editor':'automatic'},
 'export': {'export_technical':'automatic','snapshot':'automatic','frame_comparison':'automatic','export_audio':'automatic','viewing':'human','delivery_acceptance':'user'}
}
VALID = {'pass','needs_work','pending_human_review','not_executed'}


def aggregate(manifest, root, stage):
    if stage not in STAGES: raise ValueError('unknown stage')
    if not manifest.get('project_id'): raise ValueError('project_id required')
    rows=[]; evidence=manifest.get('evidence',{}); requirements=manifest.get('requirements',{})
    for section, checks in STAGES.items():
        for name, kind in checks.items():
            key=section+'.'+name; required=requirements.get(key,[]); record=evidence.get(key)
            row={'check':key,'kind':kind,'status':'not_executed','issues':[], 'required_subjects':required}
            if not required or any(x not in manifest.get('subjects',{}) for x in required):
                row['issues'].append('未配置完整的检查对象')
            elif record:
                current,missing=fingerprints(root,{x:manifest['subjects'][x] for x in required})
                report=resolve(root,record.get('report',''))
                if missing: row.update(status='needs_work',issues=['检查对象缺失']+missing)
                elif current!=record.get('subjects'):
                    changed=[x for x in current if current[x]!=record.get('subjects',{}).get(x)]
                    row.update(status='needs_work',issues=['检查对象版本已变化：'+', '.join(changed)+'；需重新检查'])
                elif not report.is_file() or digest(report)!=record.get('report_sha256'):
                    row.update(status='needs_work',issues=['检查证据缺失或已变化'])
                elif record.get('kind')!=kind:
                    row.update(status='needs_work',issues=['自动检查、人工审读与用户接受类型不匹配'])
                else:
                    receipt=read(report)
                    bound=receipt.get('project_id')==manifest['project_id'] and receipt.get('check')==key and receipt.get('subjects')==current
                    status=receipt.get('status','not_executed')
                    if not bound or status not in VALID:
                        row.update(status='needs_work',issues=['证据未绑定当前项目、检查项与版本'])
                    elif kind in ('human','user') and (not receipt.get('reviewer') or not receipt.get('scope') or not receipt.get('record')):
                        row.update(status='pending_human_review',issues=['缺少实际审阅者、范围或反馈记录'])
                    elif kind=='automatic' and not receipt.get('source_report'):
                        row.update(status='not_executed',issues=['缺少实际检查报告'])
                    else:
                        row['status']=status;row['evidence']=str(report)
                        if kind=='automatic':
                            source=resolve(root,receipt['source_report'])
                            if not source.is_file() or digest(source)!=receipt.get('source_report_sha256'):
                                row.update(status='needs_work',issues=['原始自动检查报告缺失或变化'])
                            elif status=='pass':
                                original=read(source)
                                for part in receipt.get('result_path','status').split('.'):
                                    original=original.get(part) if isinstance(original,dict) else None
                                if original not in ('pass', 'passed', True):
                                    row.update(status='needs_work',issues=['原始检查未通过，不可汇总为通过'])
                        row['issues']+=receipt.get('issues',[])
            if row['status']=='not_executed' and kind!='automatic':row['status']='pending_human_review'
            rows.append(row)
        if section==stage:break
    statuses={r['status'] for r in rows}
    status='needs_work' if 'needs_work' in statuses else 'not_executed' if 'not_executed' in statuses else 'pending_human_review' if 'pending_human_review' in statuses else 'pass'
    return {'project_id':manifest['project_id'],'stage':stage,'status':status,'manifest_sha256':canonical(manifest),
            'checks':rows,'deferred':manifest.get('deferred',[]),'scope':'Evidence aggregation; does not replace export publication gates or perform human review'}


def markdown(result):
    names={'pass':'通过','needs_work':'需处理','pending_human_review':'待人工确认','not_executed':'未执行'}
    lines=['# 分阶段验收', '', f"项目：{result['project_id']}  阶段：{result['stage']}  结论：{names[result['status']]}", '', '| 检查项 | 类型 | 状态 | 待办 |','|---|---|---|---|']
    for r in result['checks']:lines.append(f"| {r['check']} | {r['kind']} | {names[r['status']]} | {'；'.join(r['issues']) or '—'} |")
    lines+=['','延期项（不代表已通过）：']+[f'- {x}' for x in result['deferred']]
    return '\n'.join(lines)+'\n'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('manifest',type=Path);p.add_argument('--root',type=Path);p.add_argument('--stage',choices=list(STAGES),required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();r=aggregate(read(a.manifest),a.root or a.manifest.parent,a.stage);write(a.out,r);a.out.with_suffix('.md').write_text(markdown(r));print(r['status']);return exit_code(r['status'])
if __name__=='__main__':raise SystemExit(run_cli(main))
