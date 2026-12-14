"""Actual EGL render verification; run in existing qualified local VTK environment."""
import json,sys,tempfile,subprocess,math,hashlib
from pathlib import Path
from fractions import Fraction
from animation_studio.engines.vtk_worker import render

def main(root):
    for index,kind in enumerate(("inverse_square","inverse_cube")):
        spec={"schema_version":1,"field":kind,"strength":1.0,"radii":[1.25,2.5],"camera_arc_deg":[-45,45],"frames":60}
        out=root/f"field_{index}"
        render(out,spec)
        report=json.loads((out/"report.json").read_bytes())
        rows=json.loads((out/"field.json").read_bytes())
        power=2+index
        assert len(rows)==28
        for row in rows:
            assert abs(math.hypot(*row["vector"])-1/row["radius"]**power)<1e-10
        video=out/"gravity.mp4"
        assert hashlib.sha256(video.read_bytes()).hexdigest()==report["video_sha256"]
        info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_frames","-of","json",str(video)],timeout=30))
        stream=info["streams"][0]
        assert (stream["width"],stream["height"])==(540,960)
        assert len(info["frames"])==60
        assert all(Fraction(int(f["best_effort_timestamp"]))*Fraction(stream["time_base"])==Fraction(i,30) for i,f in enumerate(info["frames"]))
        subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True,timeout=30)
        assert len(set(report["sampled_render_hashes"]))==5
        print("VTK_NATIVE_PASS",kind,report["video_sha256"],flush=True)
if __name__=="__main__":
    main(Path(sys.argv[1]))
