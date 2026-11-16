"""Read-only signal diagnostics. Transient candidates require listening; no noise-free pass."""
from check_status import exit_code, plan_status, run_cli
from pathlib import Path
import argparse,json,subprocess,hashlib,math
import numpy as np
def decode(p,sr=48000):
    return np.frombuffer(subprocess.check_output(['ffmpeg','-v','error','-nostdin','-i',str(p),'-map','0:a:0','-ac','1','-ar',str(sr),'-f','f32le','pipe:1']),dtype='<f4').astype(float)
def inspect(path,reference=None,joins=None,sr=48000):
    x=decode(path,sr);delta=np.abs(np.diff(x));peaks=np.where(delta>.25)[0];events=[]
    for i in peaks:
        if events and i/sr-events[-1]['end_seconds']<.08:
            events[-1]['end_seconds']=int(i)/sr
            if delta[i]>events[-1]['max_step']:events[-1].update(max_step=float(delta[i]),peak_seconds=int(i)/sr)
        else:events.append({'start_seconds':int(i)/sr,'end_seconds':int(i)/sr,'peak_seconds':int(i)/sr,'max_step':float(delta[i])})
    events=sorted(events,key=lambda e:-e['max_step'])[:30]
    report={'file':str(path),'sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'sample_rate':sr,'duration':len(x)/sr,'peak_amplitude':float(np.max(abs(x))),'hard_clipped_samples':int(np.sum(abs(x)>=.99997)),'rms_dbfs':float(20*np.log10(np.sqrt(np.mean(x*x))+1e-12)),'transient_candidates':events,'status':'signal_checked_listening_required','scope':'Large sample steps can be speech consonants; neither their presence nor absence certifies audible clicks or noise-free quality'}
    if reference:
        ref=decode(reference,sr);n=min(len(x),len(ref));report['reference_waveform_correlation']=float(np.corrcoef(x[:n],ref[:n])[0,1]);report['reference_scope']='Checks whether output preserves the source waveform; does not certify speaker identity or perceptual quality'
    if joins:
        report['joins']=[]
        for point in joins:
            t=float(point['start'] if isinstance(point,dict) else point);i=round(t*sr)
            if not 0<i<len(x):continue
            step=float(abs(x[i]-x[i-1]));report['joins'].append({'seconds':t,'sample_step':step,'step_dbfs':float(20*math.log10(step+1e-12))})
    return report
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('audio',type=Path);p.add_argument('--reference',type=Path);p.add_argument('--joins',type=Path);p.add_argument('--report',type=Path,required=True);a=p.parse_args();j=json.loads(a.joins.read_text()) if a.joins else None;j=j.get('chunks',j) if isinstance(j,dict) else j;r=inspect(a.audio,a.reference,j);a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:r[k] for k in ['status','duration','hard_clipped_samples','peak_amplitude']},ensure_ascii=False));return exit_code(r['status'])
if __name__=='__main__':raise SystemExit(run_cli(main))
