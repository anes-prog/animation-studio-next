"""Compare identical generic motion with Manim, Pillow and Cairo, on one CPU set."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from animation_studio.contracts.semantic import resource
from animation_studio.engines.vector_compare import admit
from animation_studio.engines.manim_ce.supervisor import execute, process_rss, scratch_bytes
from animation_studio.runtime.store import RunStore
from animation_studio.runtime.portability import clean_env
from animation_studio.media.verify import sha256_file, full_decode
from animation_studio.quality.inspect import Expectation, decode_samples, measure, contact_sheet

ROOT=Path(__file__).resolve().parents[3]
N=480


def fixture(revision):
    j=json.loads((ROOT/"examples/contracts/orbit-v1.json").read_bytes())
    style=lambda c:{"fill":c,"stroke":c,"stroke_width":0}
    s=dict(schema_version="1.0",scene_id="vector_comparison",duration_frames=N,
        visual_goal="Compare identical coordinate motion in three renderers.",claim_ids=[],style_id="demo",
        objects=[
            dict(id="rail",type="line",position=[0,0],start=[-2.5,0],end=[2,0],style={"stroke":"#42D9F5","stroke_width":4}),
            dict(id="plate",type="rect",position=[-.25,-2],width=3.5,height=.8,style=style("#334455")),
            dict(id="marker",type="circle",position=[-2.4,0],radius=.27,style=style("#F4C44E"),z_index=2)],
        variables=[],relations=[],camera={"type":"fixed"},
        events=[dict(id="move",op="move",target_id="marker",start_frame=0,end_frame=N,easing="linear",
                     params={"from":[-2.4,0],"to":[1.8,0]})],
        expected_motion=[dict(object_id="marker",kind="move",start_frame=0,end_frame=N)],
        required_capabilities=["geometry","continuous_motion"])
    j.update(job_id="vector_benchmark",renderer_commit=revision,budget_id="pilot_math_2d_v1",scenes=[s])
    return json.dumps(j,sort_keys=True,indent=2).encode()+b"\n"


def monitored_backend(backend,job,out,root,ff,fp,budget):
    home=root/("home-"+backend);home.mkdir()
    env={**clean_env(home,root,media=True),"OPENBLAS_NUM_THREADS":"2","OMP_NUM_THREADS":"2"}
    argv=[sys.executable,"-I","-m","animation_studio.engines.vector_compare",str(job),backend,str(out),
          "--ffmpeg",ff,"--ffprobe",fp]
    start=time.monotonic();rss=scratch=0
    p=subprocess.Popen(argv,env=env,cwd=root,stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    try:
        while True:
            rss=max(rss,process_rss(p.pid))
            scratch=max(scratch,scratch_bytes(root))
            if rss>=.9*budget["max_rss_bytes"] or scratch>=.9*budget["max_scratch_bytes"]:
                raise RuntimeError("VECTOR_RESOURCE_GUARD")
            if time.monotonic()-start>=budget["max_wall_seconds"]:
                raise RuntimeError("VECTOR_TIMEOUT")
            if p.poll() is not None:break
            time.sleep(.2)
        if p.returncode:raise RuntimeError("VECTOR_WORKER_FAILED_"+backend)
    finally:
        try:os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        p.wait(timeout=5)
    return dict(wall_seconds=round(time.monotonic()-start,3),sampled_peak_tree_rss_bytes=rss,
                sampled_peak_scratch_bytes=scratch,sample_interval_seconds=.2)


def verify(path,ff,fp):
    # The analytic oracle is independent of both the shared compiler and native backends.
    ids=[0,120,240,360,479]
    frames=decode_samples(path,width=540,height=960,count=N,indices=ids,ffmpeg=ff,ffprobe=fp)
    e=Expectation("marker",(244,196,78),(20,45,225,388),0,N,"translate",100,400,20)
    errors=[]
    for i,f in frames.items():
        m=measure(f,e)
        assert e.min_pixels<=m["pixels"]<=e.max_pixels,(i,m)
        x=134.5+30*(-2.4+4.2*i/N)
        errors.append(math.dist(m["centroid"],(x,239.5)))
    assert max(errors)<=1.5,errors
    full_decode(path,ff)
    return {"sha256":sha256_file(path),"bytes":path.stat().st_size,"frames":N,
            "width":540,"height":960,"max_marker_error_analysis_px":max(errors),
            "sampled_frames":ids,"full_decode":"PASS","cfr_pts":"PASS"},contact_sheet(frames,ids)


def main(root,revision,lock):
    assert sys.platform.startswith("linux")
    from importlib.metadata import version
    raw=fixture(revision);admit(raw)
    budget=resource("budgets.example.json")
    assert shutil.disk_usage(root.parent).free>=budget["preflight"]["min_free_scratch_bytes"]
    root=root.resolve();root.mkdir()
    work=root/"work";work.mkdir()
    out=root/"evidence";out.mkdir()
    job=root/"job.json";job.write_bytes(raw)
    ff,fp=(str(Path(shutil.which(x)).resolve()) for x in ("ffmpeg","ffprobe"))
    results={}
    manim=execute(raw,work,lock,revision,resolution="preview")
    with RunStore(work,"vector_benchmark") as store:
        source=store.output_path("render_scene","video")
        p=out/"manim.mp4";shutil.copyfile(source,p)
        assert sha256_file(p)==manim["sha256"]
    for backend in ("manim","pillow","cairo"):
        path=out/(backend+".mp4")
        metrics=manim["metrics"] if backend=="manim" else monitored_backend(
            backend,job,path,root,ff,fp,budget["budget"])
        media,sheet=verify(path,ff,fp)
        (out/(backend+".ppm")).write_bytes(sheet)
        results[backend]={"metrics":metrics,"media":media}
    (out/"job.json").write_bytes(raw)
    report={"scope":"synthetic common geometry comparison","source_commit":revision,
            "versions":{"manim":version("manim"),"pillow":version("Pillow"),"cairo":version("pycairo")},
            "results":results,"notes":["RSS is sampled process-group sum, not unique memory.",
            "Scratch observations have different baseline directories; not directly comparable.",
            "One warm-run benchmark of a restricted common subset, not general capability approval.",
            "No photo asset admission or production, editorial or commercial approval."],
            "human_playback":"NOT_RUN","production_approved":False}
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,sort_keys=True),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("revision");p.add_argument("lock",type=Path)
    a=p.parse_args();main(a.root,a.revision,a.lock.resolve())
