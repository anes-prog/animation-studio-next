"""Development-only scene dispatch. No installation, provider call or fallback."""
from contextlib import contextmanager
from copy import deepcopy
import hashlib,json,math,os,shutil,signal,subprocess,sys,time
from pathlib import Path
from .registry import scene_engine
from .duration import valid_scene_frames
from ..contracts.semantic import validate, resource
from ..runtime.manifest import encode
from ..runtime.portability import clean_env
from ..runtime.store import RunStore
from ..media.probe import require,video_grid
from ..media.verify import sha256_file,full_decode

def engine_entry(entry):
    engine=scene_engine(entry.get("engine","manim_ce"))
    if engine.id=="vtk_3d":
        expected={"engine","scene_id","engine_spec","phrases"}
    else:
        expected={"job_file","job_sha256","phrases","oracle","event_anchors"}
        if "engine" in entry:expected.add("engine")
        if engine.id=="physics_scipy":expected.add("engine_spec")
    require(set(entry)==expected,"SCENE_ENGINE_ENTRY")
    return engine

def field_spec(spec,n):
    from .scientific_3d import validate_spec
    require(isinstance(spec,dict) and "frames" not in spec,"FIELD_DURATION_FROM_AUDIO_ONLY")
    require(valid_scene_frames(n,engine="vtk_3d"),"FIELD_NARRATED_DURATION")
    return validate_spec({**spec,"frames":n})

def bind_physics(scene,spec,n):
    """Compile only a declared, static ideal-pendulum graph."""
    from ..simulation.pendulum import Pendulum,solve,rotation_events
    require(isinstance(spec,dict) and set(spec)=={"kind","group_id","length_m","gravity_m_s2","angle_rad","velocity_rad_s"}
            and spec["kind"]=="ideal_nonlinear_pendulum","PHYSICS_SPEC")
    require(not scene["events"] and not scene["expected_motion"] and not scene["relations"] and not scene["variables"]
            and scene["camera"]["type"]=="fixed","PHYSICS_AUTHORED_MOTION_CONFLICT")
    s=deepcopy(scene);objects={o["id"]:o for o in s["objects"]};g=objects.get(spec["group_id"])
    require(g is not None and g["type"]=="group" and len(g["children"])==2
            and g.get("scale",1)==1 and g.get("rotation_rad",0)==spec["angle_rad"],"PHYSICS_GROUP")
    require(not any(g["id"] in o.get("children",[]) for o in s["objects"]),"PHYSICS_NESTED_GROUP")
    members=[objects[i] for i in g["children"]]
    require(sorted(o["type"] for o in members)==["circle","line"],"PHYSICS_ROD_BOB")
    rod=next(o for o in members if o["type"]=="line");bob=next(o for o in members if o["type"]=="circle")
    require(rod["position"]==[0,0] and rod["start"]==[0,0] and rod["end"][0]==0
            and -4<=rod["end"][1]<=-.5 and bob["position"]==rod["end"]
            and all(o.get("scale",1)==1 and o.get("rotation_rad",0)==0 for o in members),"PHYSICS_GEOMETRY")
    p=Pendulum(length_m=spec["length_m"],gravity_m_s2=spec["gravity_m_s2"],angle_rad=spec["angle_rad"],
               velocity_rad_s=spec["velocity_rad_s"],frames=n)
    result=solve(p);events,error=rotation_events(result,stride=max(1,math.ceil(n/128)))
    require(error*abs(rod["end"][1])*120*scene["camera"].get("zoom",1)<=2,"PHYSICS_INTERPOLATION_BUDGET")
    for e in events:e["target_id"]=g["id"]
    s.update(duration_frames=n,events=events,expected_motion=[{"object_id":g["id"],"kind":"rotate","start_frame":0,"end_frame":n}])
    result["binding"]={"group_id":g["id"],"visual_length":-rod["end"][1],"max_interpolation_error_rad":error,"event_count":len(events)}
    return s,result

def admit_v1(raw,engine):
    checked=validate(raw);scene=checked.job.as_dict()["scenes"][0]
    require(set(scene["required_capabilities"])<=scene_engine(engine).capabilities,"SCENE_ENGINE_CAPABILITY")
    if engine=="pycairo":
        from .vector_compare import admit
        admit(raw)
    else:
        from .manim_ce.compiler import check_scene
        check_scene(scene)

def _guarded(argv,stage,root,*,egl=False):
    from .manim_ce.supervisor import process_rss,scratch_bytes
    require(sys.platform=="linux","ALTERNATIVE_ENGINE_LINUX_ONLY")
    policy=resource("budgets.example.json");budget=policy["budget"]
    require(shutil.disk_usage(root).free>=policy["preflight"]["min_free_scratch_bytes"],"ENGINE_FREE_SCRATCH")
    mem=int(next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
    require(mem>=policy["preflight"]["min_available_memory_bytes"],"ENGINE_FREE_MEMORY")
    cpus=sorted(os.sched_getaffinity(0));require(len(cpus)>=2,"ENGINE_CPU")
    home=stage/"home";home.mkdir()
    env={**clean_env(home,stage,media=True),"OPENBLAS_NUM_THREADS":"2","OMP_NUM_THREADS":"2","LP_NUM_THREADS":"2","PYTHONNOUSERSITE":"1"}
    if egl:env.update(VTK_DEFAULT_OPENGL_WINDOW="vtkEGLRenderWindow",LIBGL_ALWAYS_SOFTWARE="1")
    start=time.monotonic();peak=0;disk=0
    with (stage/"worker.log").open("wb") as log:
        p=subprocess.Popen(["taskset","-c",",".join(map(str,cpus[:2])),*map(str,argv)],cwd=stage,env=env,
                           stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            while True:
                peak=max(peak,process_rss(p.pid));disk=max(disk,scratch_bytes(root))
                require(peak<.9*budget["max_rss_bytes"] and disk<.9*budget["max_scratch_bytes"],"ENGINE_RESOURCE_GUARD")
                require((stage/"worker.log").stat().st_size<=65536,"ENGINE_LOG_BUDGET")
                require(time.monotonic()-start<budget["max_wall_seconds"],"ENGINE_WALL_TIMEOUT")
                if p.poll() is not None:break
                time.sleep(.2)
            require(p.returncode==0,"ALTERNATIVE_ENGINE_FAILED")
        finally:
            try:os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            p.wait(timeout=5)
    return {"wall_seconds":round(time.monotonic()-start,3),"sampled_peak_tree_rss_bytes":peak,"sampled_peak_scratch_bytes":disk}

def verify_field(root,spec):
    rows=json.loads((root/"field.json").read_bytes());report=json.loads((root/"report.json").read_bytes())
    require(report["spec"]==spec and report["backend"]=="vtkEGLRenderWindow" and not report["hardware_gpu_used"]
            and len(rows)==28,"VTK_REPORT")
    power=2 if spec["field"]=="inverse_square" else 3
    for r in spec["radii"]:
        subset=[row for row in rows if row["radius"]==r]
        require(len(subset)==14,"VTK_FIELD_COUNT")
        for row in subset:
            p,g=row["position"],row["vector"];mag=spec["strength"]/r**power
            require(abs(math.hypot(*p)-r)<1e-10 and abs(math.hypot(*g)-mag)<1e-10
                    and abs(sum(a*b for a,b in zip(p,g))+r*mag)<1e-10
                    and abs(row["visual_length"]-report["arrow_scale"]*mag)<1e-10,"VTK_FIELD_ORACLE")
    require(sha256_file(root/"gravity.mp4")==report["video_sha256"],"VTK_VIDEO_HASH")
    return report

def inspect_field(scene_id,frames):
    import numpy as np
    hashes=set()
    for frame in frames.values():
        a=np.frombuffer(frame,dtype=np.uint8).reshape(480,270,3)[100:330]
        require(np.count_nonzero(a.max(axis=2)>75)>50,"VTK_DECODED_FIELD_MISSING")
        hashes.add(hashlib.sha256(a.tobytes()).hexdigest())
    require(len(hashes)==len(frames)==5,"VTK_DECODED_MOTION_MISSING")
    return {"scene_id":scene_id,"scope":"decoded_field_view_and_numeric_oracle","sample_indices":sorted(frames),
            "distinct_field_views":len(hashes),"issues":[],"status":"NO_SAMPLED_ISSUES","editorial_approved":False,"production_approved":False}

@contextmanager
def render_scene(job,root,lock,revision,*,vtk_python=None):
    from .manim_ce.supervisor import execute
    engine=scene_engine(job.get("engine","manim_ce"));n=job["frames"]
    if engine.id in ("manim_ce","physics_scipy"):
        worker=execute(job["raw"],root,lock,revision,resolution="final")
        worker["engine"]=engine.id
        if engine.id=="physics_scipy":worker["physics_oracle"]=job["physics"]["oracle"];worker["physics_binding"]=job["physics"]["binding"]
        with RunStore(root,job["job_id"]) as store:
            yield worker,store.output_path("render_scene","video")
        return
    stage=Path(root)/job["job_id"];stage.mkdir(mode=0o700)
    ff,fp=(shutil.which(x) for x in ("ffmpeg","ffprobe"));require(ff and fp,"ENGINE_MEDIA_MISSING")
    final=stage/"final.mp4"
    if engine.id=="pycairo":
        (stage/"job.json").write_bytes(job["raw"])
        metrics=_guarded([sys.executable,"-I","-m","animation_studio.engines.vector_compare",stage/"job.json","cairo",final,
                          "--ffmpeg",ff,"--ffprobe",fp,"--resolution","final"],stage,root)
        worker={"native_dimensions":[1080,1920]}
    else:
        require(vtk_python is not None,"VTK_EXPLICIT_LOCAL_PYTHON_REQUIRED")
        python=Path(vtk_python).absolute()
        require(python.is_file() and os.access(python,os.X_OK),"VTK_LOCAL_PYTHON")
        spec=job["engine_spec"];(stage/"spec.json").write_bytes(encode(spec));native=stage/"native"
        metrics=_guarded([python,"-I","-m","animation_studio.engines.vtk_worker",native,stage/"spec.json"],stage,root,egl=True)
        field=verify_field(native,spec)
        video_grid(native/"gravity.mp4",width=540,height=960,count=n,ffprobe=fp);full_decode(native/"gravity.mp4",ff)
        subprocess.run([ff,"-v","error","-nostdin","-n","-threads","2","-i",str(native/"gravity.mp4"),
                        "-vf","scale=1080:1920:flags=lanczos,setsar=1","-an","-c:v","libx264","-preset","fast",
                        "-threads","2","-pix_fmt","yuv420p","-r","30","-fps_mode","cfr",str(final)],check=True,timeout=180)
        worker={"native_dimensions":[540,960],"upscaled_for_caption_pipeline":True,"scientific_field":field}
    video_grid(final,width=1080,height=1920,count=n,ffprobe=fp);full_decode(final,ff)
    worker.update(engine=engine.id,width=1080,height=1920,frame_count=n,sha256=sha256_file(final),bytes=final.stat().st_size,
                  decode="PASS",pts="PASS",layout={"samples":[],"warnings":[],"status":"NOT_SUPPORTED_BY_ENGINE"},
                  metrics=metrics,renderer_commit=revision,production_approved=False)
    yield worker,final
