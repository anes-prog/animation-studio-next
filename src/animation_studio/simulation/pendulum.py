"""Bounded nonlinear pendulum candidate, SI units, existing locked SciPy only."""
from dataclasses import dataclass
import math
from importlib.metadata import version

from ..runtime.manifest import encode, digest
from ..engines.duration import valid_scene_frames

FPS=30
SCIPY_VERSION="1.18.1"


@dataclass(frozen=True)
class Pendulum:
    length_m: float=2.5
    gravity_m_s2: float=9.81
    angle_rad: float=.5
    velocity_rad_s: float=0.0
    frames: int=480

    def validate(self):
        for x,lo,hi in ((self.length_m,.5,5),(self.gravity_m_s2,1,20),
                        (self.angle_rad,-1.2,1.2),(self.velocity_rad_s,-1,1)):
            if type(x) not in (float,int) or not math.isfinite(x) or not lo<=x<=hi:
                raise ValueError("PENDULUM_PARAMETER")
        if not valid_scene_frames(self.frames,engine="physics_scipy"):
            raise ValueError("PENDULUM_FRAME_BUDGET")


def energy(p,a,w):
    return .5*p.length_m**2*w*w+p.gravity_m_s2*p.length_m*(1-math.cos(a))


def independent_verlet(p):
    """Independent fixed 1/960 s velocity-Verlet reference, not SciPy."""
    p.validate()
    a,w=p.angle_rad,p.velocity_rad_s
    dt=1/(FPS*32)
    k=p.gravity_m_s2/p.length_m
    result=[(a,w)]
    for _ in range(p.frames):
        for _ in range(32):
            v=w-.5*dt*k*math.sin(a)
            a+=dt*v
            w=v-.5*dt*k*math.sin(a)
        result.append((a,w))
    return result


def solve(p):
    p.validate()
    if version("scipy")!=SCIPY_VERSION:
        raise ValueError("SCIPY_LOCK_MISMATCH")
    import numpy as np
    from scipy.integrate import solve_ivp
    times=np.arange(p.frames+1,dtype=float)/FPS
    k=p.gravity_m_s2/p.length_m
    solution=solve_ivp(lambda t,y:(y[1],-k*math.sin(y[0])),(0,p.frames/FPS),
                       (p.angle_rad,p.velocity_rad_s),method="DOP853",
                       t_eval=times,rtol=1e-11,atol=1e-13,max_step=1/FPS)
    if not solution.success or solution.y.shape!=(2,p.frames+1) or not np.isfinite(solution.y).all():
        raise ValueError("ODE_FAILED")
    a,w=solution.y
    independent=independent_verlet(p)
    error=max(abs(float(x)-y[0]) for x,y in zip(a,independent))
    velocity_error=max(abs(float(x)-y[1]) for x,y in zip(w,independent))
    initial=energy(p,p.angle_rad,p.velocity_rad_s)
    drift=max(abs(energy(p,float(x),float(y))-initial) for x,y in zip(a,w))
    if error>1e-4 or velocity_error>2e-4 or drift>1e-7*max(1,initial):
        raise ValueError("NUMERICAL_ORACLE_FAILED")
    rows=[[i,float(a[i]),float(w[i]),energy(p,float(a[i]),float(w[i]))] for i in range(p.frames+1)]
    return {"schema_version":1,"kind":"ideal_nonlinear_pendulum","solver":"scipy DOP853",
            "solver_version":SCIPY_VERSION,"fps":FPS,
            "columns":["frame","angle_rad","angular_velocity_rad_s","specific_energy_J_kg"],
            "shape":[p.frames+1,4],"parameters":dict(length_m=p.length_m,gravity_m_s2=p.gravity_m_s2,
                 angle_rad=p.angle_rad,velocity_rad_s=p.velocity_rad_s,frames=p.frames),
            "rows":rows,"oracle":{"method":"independent_velocity_verlet_32_substeps_per_frame",
            "max_angle_error_rad":error,"max_velocity_error_rad_s":velocity_error,
            "max_specific_energy_drift_J_kg":drift},"scope":"ideal frictionless point mass; no damping or drive"}


def rotation_events(result,stride=4):
    """Compile a sampled solution to generic piecewise linear group rotation.
    Reject if event or interpolation budget exceeds the verified fixture bounds."""
    if type(stride) is not int or stride<1:
        raise ValueError("STRIDE")
    frames=result["parameters"]["frames"]
    cuts=[*range(0,frames,stride),frames]
    if len(cuts)-1>128:
        raise ValueError("EVENT_BUDGET")
    rows=result["rows"];events=[];worst=0.
    for a,b in zip(cuts,cuts[1:]):
        x,y=rows[a][1],rows[b][1]
        for i in range(a,b+1):
            worst=max(worst,abs(rows[i][1]-(x+(y-x)*(i-a)/(b-a))))
        events.append(dict(id=f"angle_{a:03d}",op="rotate",target_id="pendulum_group",
                           start_frame=a,end_frame=b,params={"from":x,"to":y},easing="linear"))
    return events,worst
