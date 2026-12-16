"""Project-owned input media. Only published files are served."""
import html
import json
import os
from pathlib import Path
import re
import subprocess
import threading
from urllib.parse import urlsplit, parse_qs

import tempfile

def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(f.name, path)




lock = threading.Lock()
active = set()
types = {'source.mp4':'video/mp4','source.jpg':'image/jpeg','transcript.txt':'text/plain; charset=utf-8'}
downloader = ['yt-dlp','--ignore-config','--no-playlist','--no-progress','--http-chunk-size','5M','-o','source.%(ext)s']


def youtube_id(url):
    parts = urlsplit(url)
    host = parts.hostname or ''
    if host != 'youtu.be' and host != 'youtube.com' and not host.endswith('.youtube.com'):
        return None
    return parse_qs(parts.query).get('v',[parts.path.rstrip('/').split('/')[-1]])[0]


def transcript(path):
    rows = []
    previous = ''
    for block in re.split(r'\n\n+',path.read_text(encoding='utf-8-sig').strip()):
        match = re.search(r'(\d+:\d\d:\d\d[.,]\d+) --> [^\n]+\n(.+)',block,re.S)
        if not match:
            continue
        lines = html.unescape(re.sub('<[^>]*>','',match[2])).splitlines()
        for line in map(str.strip,lines):
            if line and line != previous:
                rows.append(match[1].replace(',','.')+'  '+line)
                previous = line
    return rows


def status(folder):
    path = folder/'status.json'
    info = json.loads(path.read_text()) if path.exists() else {'stage':'待导入'}
    info['uploaded'] = (folder/'upload').is_file()
    info['busy'] = folder in active
    if not info['busy'] and info['stage'] not in ('已完成','待导入','导入失败'):
        info['stage']='导入中断，可继续'
    return info


def start(folder,project):
    with lock:
        if folder in active or status(folder)['stage']=='已完成':
            return
        folder.mkdir(parents=True,exist_ok=True)
        active.add(folder)
        threading.Thread(target=run,args=(folder,project),daemon=True).start()


def run(folder,project):
    info = status(folder)
    info.pop('error',None)
    url = project['source']
    def publish(stage):
        info['stage']=stage
        atomic_json(folder/'status.json',{k:v for k,v in info.items() if k not in ('busy','uploaded')})

    def call(args,optional=False):
        result=subprocess.run(args,cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10800)
        if result.returncode and not optional:
            code=re.search(rb'HTTP Error (\d+)',result.stderr)
            raise ValueError(args[0]+' 执行失败'+(' HTTP '+code[1].decode() if code else ''))
        return result.stdout

    try:
        publish('读取视频信息')
        video=folder/'source.mp4'
        if url:
            host=urlsplit(url).hostname
            expected=youtube_id(url)
            if expected is not None:
                if not re.fullmatch('[a-zA-Z0-9_-]{11}',expected):
                    raise ValueError('请使用单条 YouTube 视频链接')
                url='https://youtu.be/'+expected
            elif host not in ('vimeo.com','www.vimeo.com','player.vimeo.com','www.tiktok.com','tiktok.com'):
                raise ValueError('暂不支持此网站，请使用本地视频')
            metadata=folder/'metadata.jsonl'
            if not metadata.exists() or not metadata.stat().st_size:
                call(downloader+['--skip-download','--write-thumbnail','--convert-thumbnails','jpg',
                     '--print-to-file','before_dl:%(.{id,title,channel,duration})j',metadata.name,url])
            meta=json.loads(metadata.read_text().splitlines()[-1])
            if expected and meta.get('id')!=expected:
                raise ValueError('视频编号与网址不匹配')
            info.update(meta)
            info['cover']=(folder/'source.jpg').is_file()
            publish('提取带时码字幕')
            if not list(folder.glob('source.*.vtt')):
                call(downloader+['--skip-download','--write-subs','--write-auto-subs',
                     '--sub-langs','zh-Hans,zh-Hant,en-orig,en','--sub-format','vtt',url],True)
        rows=[]
        for path in sorted(folder.glob('source.*.vtt'),key=lambda p:not p.name.startswith('source.zh')):
            rows=transcript(path)
            if rows:
                info['method']='平台字幕 · '+path.name[7:-4]
                break
        if rows:
            (folder/'transcript.txt').write_text('\n'.join(rows)+'\n')
            info['lines']=len(rows)
        if not video.exists():
            media=folder/'upload'
            if not media.exists():
                publish('使用 CMM 下载原片')
                cli=Path.home()/'.agents/skills/cmm-content-downloader/scripts/cmm-content-downloader.mjs'
                call(['node',str(cli),'run',url,'--mode','download','--output',str(folder/'cmm')],True)
                for manifest in (folder/'cmm').glob('content/*/*/content_item.json'):
                    item=json.loads(manifest.read_text())
                    if expected and item.get('content_id')!=expected:
                        continue
                    for resource in item.get('resources',[]):
                        if resource.get('role')=='video' and resource.get('status')=='complete':
                            candidate=(manifest.parent/resource['path']).resolve()
                            if candidate.is_relative_to(folder.resolve()) and candidate.is_file():
                                media=candidate
                if not media.exists():
                    raise ValueError('CMM 未取得完整原片，可重试或补入同一视频')
            publish('准备本地视频')
            call(['ffmpeg','-y','-protocol_whitelist','file','-i',str(media),'-map','0:v:0','-map','0:a:0',
                  '-c:v','libx264','-preset','fast','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart','prepared.mp4'])
            video=folder/'prepared.mp4'
        publish('检查原片')
        probe=json.loads(call(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_type','-of','json',video.name]))
        if not {'audio','video'} <= {s['codec_type'] for s in probe['streams']}:
            raise ValueError('原片缺少视频或音频轨道')
        duration=float(probe['format']['duration'])
        if info.get('duration') and abs(duration-info['duration'])>3:
            raise ValueError('原片时长与来源不符')
        if video.name=='prepared.mp4':
            video.replace(folder/'source.mp4')
            video=folder/'source.mp4'
        info.update(video=True,duration=duration)
        if not info.get('cover'):
            call(['ffmpeg','-y','-i',video.name,'-frames:v','1','source.jpg'])
            info['cover']=True
        if not rows:
            publish('本地语音转录中')
            model=os.getenv('VIDEO_DOWNLOAD_TRANSCRIBE_MODEL',str(Path.home()/'.video-download-transcribe/models/ggml-small.bin'))
            call(['ffmpeg','-y','-i',video.name,'-ar','16000','-ac','1','speech.wav'])
            call(['whisper-cli','-m',model,'-l','auto','-f','speech.wav','-osrt','-of','speech'])
            rows=transcript(folder/'speech.srt')
            if not rows:
                raise ValueError('没有识别到有效语音')
            (folder/'transcript.txt').write_text('\n'.join(rows)+'\n')
            info.update(lines=len(rows),method='本地 Whisper 转录')
        publish('已完成')
    except Exception as exc:
        info['error']=str(exc)[:170] if isinstance(exc,ValueError) else type(exc).__name__
        publish('导入失败')
    finally:
        with lock:
            active.discard(folder)
