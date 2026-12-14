"""Fixed synthetic scientific 3D probe; local VTK EGL CPU only, not production."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
from importlib.metadata import version

from animation_studio.engines.scientific_3d import validate_spec,field_rows,camera_position
W,H,FPS=540,960,30


def field():
    """GM=1: g=-r/|r|^3; samples at r and 2r, no singular origin."""
    dirs=[(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]
    dirs += [(a,b,c) for a in (-1,1) for b in (-1,1) for c in (-1,1)]
    rows=[]
    for r in (1.25,2.5):
        for d in dirs:
            p=[r*x/math.sqrt(sum(v*v for v in d)) for x in d]
            norm=math.sqrt(sum(x*x for x in p))
            rows.append(dict(radius=r,position=p,vector=[-x/norm**3 for x in p]))
    return rows


def render(out,spec):
    validate_spec(spec)
    N=spec["frames"];power=2 if spec["field"]=="inverse_square" else 3
    strength=spec["strength"];inner,outer=spec["radii"]
    if sys.platform!='linux' or version('vtk')!='9.6.2' or os.environ.get('DISPLAY') or os.environ.get('VTK_DEFAULT_OPENGL_WINDOW')!='vtkEGLRenderWindow' or os.environ.get('LIBGL_ALWAYS_SOFTWARE')!='1':
        raise RuntimeError('REQUIRE_EXACT_LOCAL_SOFTWARE_EGL')
    if not out.parent.is_dir() or out.exists() or shutil.disk_usage(out.parent).free<256*1024**2:
        raise RuntimeError('OUTPUT_PREFLIGHT')
    import numpy as np
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy
    from PIL import Image, ImageDraw, ImageFont
    start=time.monotonic();out.mkdir(mode=0o700)
    rows=field_rows(spec);errors=[0.,0.,0.]
    r=vtk.vtkRenderer();r.SetBackground(10/255,16/255,24/255)
    w=vtk.vtkRenderWindow();w.SetOffScreenRendering(1);w.SetSize(W,H);w.SetMultiSamples(4);w.AddRenderer(r)
    sphere=vtk.vtkSphereSource();sphere.SetRadius(.32);sphere.SetThetaResolution(48);sphere.SetPhiResolution(32)
    sm=vtk.vtkPolyDataMapper();sm.SetInputConnection(sphere.GetOutputPort())
    a=vtk.vtkActor();a.SetMapper(sm);a.GetProperty().SetColor(.96,.72,.26);a.GetProperty().SetSpecular(.35);r.AddActor(a)
    arrow=vtk.vtkArrowSource();arrow.SetTipRadius(.13);arrow.SetShaftRadius(.046);arrow.SetTipLength(.32)
    am=vtk.vtkPolyDataMapper();am.SetInputConnection(arrow.GetOutputPort())
    for row in rows:
        p=np.array(row['position']);g=np.array(row['vector']);radius=row['radius'];mag=float(np.linalg.norm(g));axis=g/mag;length=1.125*mag
        ref=np.array([0.,0.,1.]) if abs(axis[2])<.9 else np.array([0.,1.,0.])
        side=np.cross(ref,axis);side/=np.linalg.norm(side);up=np.cross(axis,side)
        mat=vtk.vtkMatrix4x4()
        for i in range(3):
            for j,v in enumerate((axis,side,up)):mat.SetElement(i,j,float((length if j==0 else max(length,.55))*v[i]))
            mat.SetElement(i,3,float(p[i]))
        a=vtk.vtkActor();a.SetMapper(am);a.SetUserMatrix(mat);a.GetProperty().SetColor(*((.20,.88,.80) if radius==inner else (.39,.62,.95)));a.GetProperty().SetAmbient(.35);r.AddActor(a)
        tip=np.array(mat.MultiplyPoint((1,0,0,1))[:3])
        errors=[max(errors[0],abs(mag-strength/radius**power)),max(errors[1],abs(float(np.dot(p/radius,axis))+1)),max(errors[2],float(np.linalg.norm(tip-(p+1.125*g))))]
        row['visual_length']=length
    ratio=rows[0]['visual_length']/rows[14]['visual_length']
    if max(errors)>1e-12 or abs(ratio-(outer/inner)**power)>1e-12:raise RuntimeError('FIELD_ORACLE')
    cam=r.GetActiveCamera();cam.ParallelProjectionOn();cam.SetParallelScale(5.7);cam.SetFocalPoint(0,0,0);cam.SetViewUp(0,0,1)
    font=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf');bold=font.with_name('DejaVuSans-Bold.ttf')
    title=ImageFont.truetype(str(bold),34);small=ImageFont.truetype(str(font),19);mid=ImageFont.truetype(str(bold),23)
    overlay=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(overlay)
    d.text((42,98),'CENTRAL FIELD IN 3D',font=title,fill='#F1F5F9');d.text((42,143),'The field points toward the mass.',font=small,fill='#B6C6D9');d.line((42,184,450,184),fill='#33475A',width=2)
    d.ellipse((42,698,55,711),fill='#33E0CC');d.text((66,694),'Inner radius',font=small,fill='#DDE8F4');d.ellipse((256,698,269,711),fill='#639EF2');d.text((280,694),'Outer radius',font=small,fill='#DDE8F4')
    d.text((42,729),f'Inner / outer strength: {ratio:.2f}',font=mid,fill='#F1F5F9');d.text((42,751),'Arrow length shows relative strength.',font=small,fill='#B6C6D9')
    ff=shutil.which('ffmpeg');video=out/'gravity.mp4'
    if not ff:raise RuntimeError('FFMPEG_REQUIRED')
    proc=subprocess.Popen([ff,'-v','error','-nostdin','-n','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{W}x{H}','-framerate',str(FPS),'-i','pipe:0','-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf','18','-vf','setsar=1','-pix_fmt','yuv420p','-movflags','+faststart',str(video)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL)
    poses=[];digests=[];backend=None;renderer_name=None
    try:
        capture=vtk.vtkWindowToImageFilter();capture.SetInput(w);capture.SetInputBufferTypeToRGB();capture.ReadFrontBufferOff()
        for i in range(N):
            pos=camera_position(spec,i);cam.SetPosition(*pos);r.ResetCameraClippingRange();w.Render()
            if i==0:
                backend=w.GetClassName();caps=w.ReportCapabilities();renderer_name=next((x.split(':',1)[1].strip() for x in caps.splitlines() if x.startswith('OpenGL renderer string:')),'')
                if backend!='vtkEGLRenderWindow' or not any(x in renderer_name.lower() for x in ('llvmpipe','softpipe')):raise RuntimeError('SOFTWARE_EGL_UNVERIFIED')
            capture.Modified();capture.Update();arr=vtk_to_numpy(capture.GetOutput().GetPointData().GetScalars()).reshape(H,W,3)
            if i in {round(k*(N-1)/4) for k in range(5)}:poses.append(dict(frame=i,position=list(pos)));digests.append(hashlib.sha256(arr.tobytes()).hexdigest())
            base=Image.new('RGBA',(W,H),(10,16,24,255))
            base.paste(Image.fromarray(np.flipud(arr).copy()).resize((486,864),Image.Resampling.LANCZOS).convert('RGBA'),(2,48))
            im=Image.alpha_composite(base,overlay).convert('RGB')
            if i in (0,N//2,N-1):im.save(out/f'frame_{i:03d}.jpg',quality=90)
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=20):raise RuntimeError('ENCODE_FAILED')
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
        w.Finalize()
    if len(set(digests))!=5:raise RuntimeError('CAMERA_MOTION_MISSING')
    report=dict(scope='fixed local synthetic 3D development probe',vtk=version('vtk'),numpy=version('numpy'),pillow=version('Pillow'),backend=backend,opengl_renderer=renderer_name,hardware_gpu_used=False,frames=N,width=W,height=H,fps=FPS,spec=spec,formula=f'g=-strength*r/|r|^{power+1}; source sphere illustrative',sample_count=len(rows),magnitude_error=errors[0],direction_error=errors[1],tip_error=errors[2],inner_outer_length_ratio=ratio,camera_poses=poses,sampled_render_hashes=digests,video_sha256=hashlib.sha256(video.read_bytes()).hexdigest(),video_bytes=video.stat().st_size,wall_seconds=round(time.monotonic()-start,3),self_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,child_peak_rss_bytes=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*1024,production_approved=False,human_playback='NOT_RUN')
    (out/'field.json').write_text(json.dumps(rows,indent=2)+'\n');(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,sort_keys=True))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('spec',type=Path);a=p.parse_args();render(a.output,json.loads(a.spec.read_bytes()))
