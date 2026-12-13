"""Independent exact media and field verification for the fixed 3D probe."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import subprocess


def verify(root):
    import numpy as np
    report=json.loads((root/'report.json').read_bytes())
    rows=json.loads((root/'field.json').read_bytes())
    assert len(rows)==28
    for row in rows:
        p=row['position'];g=row['vector'];r=row['radius']
        assert r in (1.25,2.5) and abs(math.hypot(*p)-r)<1e-12
        assert abs(math.hypot(*g)-1/r**2)<1e-12 and abs(sum(a*b for a,b in zip(p,g))+1/r)<1e-12
        assert abs(row['visual_length']-1.125/r**2)<1e-12
    assert sum(r['radius']==1.25 for r in rows)==14
    assert sum(r['radius']==2.5 for r in rows)==14
    p=root/'gravity.mp4'
    assert hashlib.sha256(p.read_bytes()).hexdigest()==report['video_sha256']
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_frames','-show_entries',
        'stream=codec_type,width,height,time_base,codec_name,pix_fmt,sample_aspect_ratio,avg_frame_rate:frame=best_effort_timestamp','-of','json',str(p)],timeout=30))
    assert len(info['streams'])==1
    s=info['streams'][0]
    assert (s['codec_type'],s['width'],s['height'],s['codec_name'],s['pix_fmt'],s['sample_aspect_ratio'],s['avg_frame_rate'])==('video',540,960,'h264','yuv420p','1:1','30/1')
    assert len(info['frames'])==120 and all(Fraction(int(f['best_effort_timestamp']))*Fraction(s['time_base'])==Fraction(i,30) for i,f in enumerate(info['frames']))
    proc=subprocess.Popen(['ffmpeg','-v','error','-xerror','-threads','2','-i',str(p),'-map','0:v:0','-threads','2','-pix_fmt','rgb24','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
    bounds=[];hashes=set()
    try:
        for i in range(120):
            raw=proc.stdout.read(540*960*3);assert len(raw)==540*960*3
            im=np.frombuffer(raw,dtype=np.uint8).reshape(960,540,3)
            fg=(im[:,:,0]>45)|(im[:,:,1]>55)|(im[:,:,2]>65)
            ys,xs=np.where(fg);assert len(xs)>0
            bounds.append([int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())])
            if i in (0,30,60,90,119):hashes.add(hashlib.sha256(im[200:680].tobytes()).hexdigest())
        assert proc.stdout.read(1)==b'' and proc.wait(timeout=10)==0
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
        proc.stdout.close()
    combined=[min(b[0] for b in bounds),min(b[1] for b in bounds),max(b[2] for b in bounds),max(b[3] for b in bounds)]
    assert 40<=combined[0] and 90<=combined[1] and combined[2]<=450 and combined[3]<=775
    assert len(hashes)==5
    return dict(video_sha256=report['video_sha256'],decoded_frames=120,field_samples=28,field_oracle='PASS',full_decode='PASS',all_pts='PASS',safe_area='PASS',foreground_bounds=combined,threshold='RGB >45/55/65; low-contrast pixels not covered',distinct_sampled_decoded_field_hashes=len(hashes),human_playback='NOT_RUN')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args();print(json.dumps(verify(a.root),sort_keys=True))
