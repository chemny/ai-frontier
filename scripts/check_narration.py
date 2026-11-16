"""Compare approved paragraphs with timestamped local ASR; never changes audio."""
from check_status import exit_code, plan_status, run_cli
import argparse, difflib, re, subprocess, tempfile, wave
from pathlib import Path
from pipeline_state import digest, canonical, read, write, resolve

CRITICAL = re.compile(r'\d+(?:[.,]\d+)*|[一二三四五六七八九十百千万亿]+|不|没有|不能|并非|可能|至少|最多|仅|美元|人民币|亿元|万元|年|月|%|％')


def normalize(text): return ''.join(c.lower() for c in text if c.isalnum())


def segments(data):
    result = []
    for item in data.get('transcription', data.get('segments', [])):
        offsets = item.get('offsets')
        start = offsets['from']/1000 if offsets else item.get('start')
        end = offsets['to']/1000 if offsets else item.get('end')
        if start is None or end is None or start < 0 or end < start: raise ValueError('ASR needs valid timestamps')
        result.append({'text': item['text'], 'start': start, 'end': end})
    if any(a['start'] > b['start'] for a, b in zip(result, result[1:])): raise ValueError('ASR timestamps out of order')
    return result


def compare(text, spans, protected=(), mappings=(), offset=0, duration=None):
    expected = normalize(text); raw = ''.join(s['text'] for s in spans); actual = normalize(raw)
    issues = []; mapped = actual
    for mapping in mappings:
        if not mapping.get('reason') or not mapping.get('reviewer'): raise ValueError('normalization needs reason and reviewer')
        old, new = normalize(mapping['from']), normalize(mapping['to'])
        if not old or not new: raise ValueError('empty normalization')
        mapped = mapped.replace(old, new)
    def location(index):
        cursor = 0
        for span in spans:
            cursor += len(normalize(span['text']))
            if index < cursor: return [offset + span['start'], offset + span['end']]
        return [offset + spans[-1]['start'], offset + spans[-1]['end']] if spans else [offset, offset]
    # Critical terms are compared BEFORE normalization so mappings cannot erase a risk.
    terms = set(CRITICAL.findall(expected)) | set(CRITICAL.findall(actual)) | {normalize(x) for x in protected}
    for term in sorted(terms):
        if term and expected.count(term) != actual.count(term):
            issues.append({'type': 'critical_term', 'expected_term': term, 'expected_count': expected.count(term), 'asr_count': actual.count(term), 'time': location(max(0, actual.find(term))), 'review': 'listen_required'})
    matcher = difflib.SequenceMatcher(None, expected, mapped, autojunk=False)
    for op, a, b, c, d in matcher.get_opcodes():
        if op == 'equal': continue
        kind = 'possible_omission' if op == 'delete' else 'possible_repeat_or_extra' if op == 'insert' else 'wording_difference'
        if op == 'delete' and b == len(expected): kind = 'possible_truncation'
        issues.append({'type': kind, 'expected': expected[a:b], 'asr': mapped[c:d], 'expected_range': [a,b],
                       'time': ([offset + spans[0]['start'], offset + spans[-1]['end']] if mappings and spans else location(c)),
                       'time_precision': 'paragraph' if mappings else 'asr_segment', 'review': 'listen_required'})
    # Gaps in ASR are candidates, not measurements proving acoustic silence.
    boundaries = [(0, spans[0]['start'])] if spans else []
    boundaries += [(a['end'], b['start']) for a,b in zip(spans,spans[1:])]
    if spans and duration is not None: boundaries.append((spans[-1]['end'], duration))
    for start,end in boundaries:
        if end-start > 3: issues.append({'type':'unrecognized_interval', 'time':[offset+start,offset+end], 'review':'listen_required'})
    if not expected or not spans: issues.append({'type':'missing_script_or_transcript','time':[offset,offset],'review':'listen_required'})
    return {'status':'pending_human_review' if issues else 'pass', 'scope':'ASR text comparison only', 'similarity':matcher.ratio(), 'raw_asr':raw, 'normalization':list(mappings), 'issues':issues}


def run(manifest, root):
    results=[]; seen=set()
    expected_ids=manifest['paragraph_ids']
    if len(expected_ids)!=len(set(expected_ids)): raise ValueError('duplicate paragraph IDs')
    for p in manifest['paragraphs']:
        if p['id'] in seen: raise ValueError('duplicate paragraph')
        seen.add(p['id']); audio=resolve(root,p['audio']); asr=resolve(root,p['asr'])
        if not audio.is_file() or not asr.is_file():
            results.append({'id':p['id'],'status':'not_executed','reason':'audio_or_asr_missing'});continue
        ah,th=digest(audio),digest(asr)
        provenance=p.get('asr_binding',{})
        valid=provenance.get('audio_sha256')==ah and provenance.get('asr_sha256')==th
        result=compare(p['text'],segments(read(asr)),p.get('protected_terms',[]),p.get('normalization',[]),p.get('offset',0),p.get('duration'))
        result.update(id=p['id'],audio_sha256=ah,asr_sha256=th,text_sha256=canonical(p['text']),asr_binding='verified' if valid else 'unverified')
        if not valid: result['status']='pending_human_review';result['issues'].append({'type':'asr_audio_binding_unverified'})
        results.append(result)
    coverage=seen==set(expected_ids) and [p['id'] for p in manifest['paragraphs']]==expected_ids
    return {'status':'pass' if coverage and all(r['status']=='pass' for r in results) and results else 'pending_human_review',
            'manifest_sha256':canonical(manifest),'coverage':coverage,'missing':sorted(set(expected_ids)-seen),'unexpected':sorted(seen-set(expected_ids)),
            'paragraphs':results,'signal_check':'not_executed','listening':'not_executed','user_acceptance':'not_inferred'}


def transcribe(audio, model, binary, out):
    """Explicit local ASR only, no model downloads and no speech synthesis."""
    if out.exists() or out.with_suffix('.binding.json').exists(): raise ValueError('choose a fresh ASR output')
    if not model.is_file(): raise ValueError('local ASR model missing')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        wav=Path(folder)/'input.wav'
        subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(audio),'-ar','16000','-ac','1',str(wav)],check=True)
        prefix=Path(folder)/'asr'
        subprocess.run([binary,'-m',str(model),'-f',str(wav),'-l','zh','-oj','-of',str(prefix)],check=True)
        value=read(prefix.with_suffix('.json'));segments(value);write(out,value)
    write(out.with_suffix('.binding.json'),{'audio_sha256':digest(audio),'asr_sha256':digest(out),'model_sha256':digest(model)})


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    c=sub.add_parser('check');c.add_argument('manifest',type=Path);c.add_argument('--root',type=Path);c.add_argument('--out',type=Path,required=True)
    t=sub.add_parser('transcribe');t.add_argument('--audio',type=Path,required=True);t.add_argument('--model',type=Path,required=True);t.add_argument('--binary',default='whisper-cli');t.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.command=='transcribe': transcribe(a.audio,a.model,a.binary,a.out)
    else:
        result=run(read(a.manifest),a.root or a.manifest.parent);write(a.out,result)
        print(result['status']);return exit_code(result['status'])
if __name__=='__main__': raise SystemExit(run_cli(main))
