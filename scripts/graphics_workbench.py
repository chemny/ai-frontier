"""Create an isolated native HyperFrames Studio project from the bundled approved templates; never overwrite."""
from pathlib import Path
import argparse,json,shutil,importlib.util
ROOT=Path(__file__).resolve().parents[1];BUNDLE=ROOT/'assets/graphics-workbench'
def main():
 a=argparse.ArgumentParser();a.add_argument('--output',required=True);a.add_argument('--plan',required=True);a.add_argument('--font',required=True);a.add_argument('--gsap',required=True);a.add_argument('--audio');args=a.parse_args()
 dst=Path(args.output).expanduser().resolve()
 if dst.exists():a.error('目标目录已存在；请使用新的隔离目录，不覆盖现有工程')
 files={k:Path(v).expanduser().resolve() for k,v in [('plan',args.plan),('font',args.font),('gsap',args.gsap)]}
 if args.audio:files['audio']=Path(args.audio).expanduser().resolve()
 for k,p in files.items():
  if not p.is_file():a.error(f'缺少{k}文件：{p}')
 p=json.loads(files['plan'].read_text());spec=importlib.util.spec_from_file_location('graphics_renderer',BUNDLE/'render.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 if p.get('lockedCount'):a.error('已有确认片段需按文档导入锁定前缀，不用通用初始化覆盖')
 if p.get('audio') and not args.audio:a.error('计划启用了音频，但未提供--audio')
 document=m.build(p);dst.mkdir(parents=True);(dst/'assets').mkdir()
 shutil.copytree(BUNDLE/'templates',dst/'templates')
 for name in ['approved.css','extension.css','graphics.css']:shutil.copyfile(BUNDLE/name,dst/'assets'/name)
 shutil.copyfile(files['font'],dst/'assets/SourceHanSansCN-VF.woff2');shutil.copyfile(files['gsap'],dst/'assets/gsap.min.js')
 if args.audio:shutil.copyfile(files['audio'],dst/'assets/narration.wav')
 (dst/'script-plan.json').write_text(json.dumps(p,ensure_ascii=False,indent=2));(dst/'index.html').write_text(document)
 print(json.dumps({'project':str(dst),'generated_video':False,'editor':'HyperFrames Studio','preview_command':['hyperframes','preview',str(dst),'--no-open']},ensure_ascii=False))
if __name__=='__main__':main()
