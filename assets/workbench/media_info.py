"""Frame counts without decimal-duration truncation."""
import json,subprocess
from fractions import Fraction

def video_frames(path,fps):
    v=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-count_frames','-show_entries','stream=nb_read_frames,avg_frame_rate,duration_ts,time_base,duration','-of','json',str(path)]))['streams'][0]
    if Fraction(v['avg_frame_rate'])==fps:return int(v['nb_read_frames'])
    duration=Fraction(v['duration_ts'])*Fraction(v['time_base']) if 'duration_ts' in v else Fraction(v['duration'])
    return int(duration*fps)
