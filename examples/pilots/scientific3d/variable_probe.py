"""Actual EGL render verification; run in existing qualified local VTK environment."""
import json,sys,tempfile,subprocess,math,hashlib
from pathlib import Path
from fractions import Fraction
from animation_studio.engines.vtk_worker import render

def main(root):
    for index,kind in enumerate(("inverse_square","inverse_cube")):
        spec={"schema_version":1,"field":kind,"strength":1.0+.25*index,"radii":[1.25,2.5-.25*index],"camera_arc_deg":[-45,45+10*index],"frames":60 if index==0 else 450}
        out=root/f"field_{index}"
        render(out,spec)
        report=json.loads((out/"report.json").read_bytes())
        rows=json.loads((out/"field.json").read_bytes())
        power=2+index
        assert len(rows)==28
        for row in rows:
            assert abs(math.hypot(*row["vector"])-spec["strength"]/row["radius"]**power)<1e-10
        video=out/"gravity.mp4"
        assert hashlib.sha256(video.read_bytes()).hexdigest()==report["video_sha256"]
        info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_frames","-of","json",str(video)],timeout=60))
        stream=info["streams"][0]
        assert (stream["width"],stream["height"])==(540,960)
        assert len(info["frames"])==spec["frames"]
        assert all(Fraction(int(f["best_effort_timestamp"]))*Fraction(stream["time_base"])==Fraction(i,30) for i,f in enumerate(info["frames"]))
        subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True,timeout=60)
        assert len(set(report["sampled_render_hashes"]))==5
        assert report["backend"]=="vtkEGLRenderWindow" and not report["hardware_gpu_used"]
        import numpy as np
        proc=subprocess.Popen(["ffmpeg","-v","error","-xerror","-threads","2","-i",str(video),"-threads","2","-pix_fmt","rgb24","-f","rawvideo","pipe:1"],stdout=subprocess.PIPE)
        hashes=set()
        try:
            for i in range(spec["frames"]):
                data=proc.stdout.read(540*960*3)
                assert len(data)==540*960*3
                if i in {round(k*(spec["frames"]-1)/4) for k in range(5)}:
                    frame=np.frombuffer(data,dtype=np.uint8).reshape(960,540,3)
                    field=frame[200:680]
                    assert np.count_nonzero(field.max(axis=2)>75)>200
                    hashes.add(hashlib.sha256(field.tobytes()).hexdigest())
            assert proc.stdout.read(1)==b"" and proc.wait(timeout=15)==0
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
            proc.stdout.close()
        assert len(hashes)==5
        (out/"independent-verification.json").write_text(json.dumps({"frames":spec["frames"],"full_decode":"PASS","all_pts":"PASS","distinct_decoded_field_hashes":len(hashes),"numeric_oracle":"PASS","video_sha256":report["video_sha256"]},indent=2)+"\n")
        print("VTK_NATIVE_PASS",kind,report["video_sha256"],flush=True)
if __name__=="__main__":
    main(Path(sys.argv[1]))
