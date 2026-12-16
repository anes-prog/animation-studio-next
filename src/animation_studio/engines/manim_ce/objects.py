"""Trusted native geometry factory; no model-provided code or native imports at module load."""
from .fonts import FONT_FAMILY
from .compiler import reveal_points,split_color

def factory(scene):
    import numpy as np
    from manim import Circle,Rectangle,Line,VMobject,Axes,Text
    def vec(p): return np.array([*p,0.0],dtype=float)
    def base(o):
        kind=o["type"]
        if kind=="circle": return Circle(radius=o["radius"])
        if kind=="rect": return Rectangle(width=o["width"],height=o["height"])
        if kind=="line": return Line(vec(o["start"]),vec(o["end"]))
        if kind in ("curve","polyline"): return VMobject().set_points_as_corners([vec(p) for p in o["points"]])
        if kind=="axes":
            ranges=[[o[k][v] for v in ("min","max","step")] for k in ("x","y")]
            m=Axes(x_range=ranges[0],y_range=ranges[1],x_length=6,y_length=4,
                   tips=False,axis_config={"include_numbers":False})
            m.move_to(np.zeros(3))
            return m
        if kind=="text":
            m=Text(o["text"],font=FONT_FAMILY,font_size=48,disable_ligatures=True)
            m.scale_to_fit_height(o["size_px"]/120)
            m.move_to(np.zeros(3))
            if o["align"]=="left": m.shift(np.array([m.width/2,0,0]))
            if o["align"]=="right": m.shift(np.array([-m.width/2,0,0]))
            return m
        raise ValueError("unsupported geometry")
    objects={o["id"]:o for o in scene["objects"] if o["type"]!="group"}
    bases={oid:base(o) for oid,o in objects.items()}
    morphs={}
    for e in scene["events"]:
        if e["op"]=="morph":
            src=e["target_id"]; dst=e["params"]["to_object_id"]
            m1,m2=bases[src].copy(),bases[dst].copy()
            m1.align_points(m2)
            morphs[src]=(m1,m2)
    def frame(states,*,bounds_sink=None):
        result=[]
        for oid,o in objects.items():
            s=states[oid]
            if s["opacity"]==0 or s["reveal"]==0:
                continue
            m=bases[oid].copy()
            if s["morph"] is not None:
                a,b=morphs[oid]
                m=a.copy().interpolate(a,b,s["morph"][1])
            reveal=s["reveal"]
            kind=o["type"]
            style=s["style"]
            fill,fa=split_color(style["fill"]);stroke,sa=split_color(style["stroke"])
            width=style["stroke_width"] if kind!="text" else o.get("style",{}).get("stroke_width",0)
            fill_factor=1.0
            if reveal<1:
                if kind=="circle":
                    # Draw the real closed outline first; never fill an open arc/chord.
                    # A fill-only circle retains its full geometry and reveals its fill.
                    has_stroke=width>0 and sa>0
                    has_fill=s["fill_enabled"] and fa>0
                    if has_stroke:
                        edge_end=.75 if has_fill else 1.0
                        fraction=min(1.0,reveal/edge_end)
                        if fraction<1:
                            m.pointwise_become_partial(bases[oid],0,fraction)
                        fill_factor=max(0.0,(reveal-edge_end)/(1-edge_end)) if has_fill else 0.0
                    else:
                        fill_factor=reveal
                elif kind!="text":
                    points=[o["start"],o["end"]] if kind=="line" else o["points"]
                    m=VMobject().set_points_as_corners([vec(p) for p in reveal_points(points,reveal)])
            m.scale(s["scale"],about_point=np.zeros(3))
            m.rotate(s["rotation_rad"],about_point=np.zeros(3))
            m.shift(vec(s["position"]))
            m.set_fill(fill,opacity=s["opacity"]*fa*fill_factor if s["fill_enabled"] else 0)
            m.set_stroke(stroke,width=width,opacity=s["opacity"]*sa)
            if kind=="text" and reveal<1:
                # Keep the full text placement, size and alignment. Reveal glyphs in
                # native text order; no token edits, reflow, or prefix re-typesetting.
                glyphs=[g for g in m.submobjects if g.family_members_with_points()]
                if not glyphs:
                    raise RuntimeError("TEXT_REVEAL_NO_GLYPHS")
                progress=reveal*len(glyphs)
                for i,g in enumerate(glyphs):
                    part=max(0.0,min(1.0,progress-i))
                    g.set_fill(fill,opacity=s["opacity"]*fa*part)
                    g.set_stroke(stroke,width=width,opacity=s["opacity"]*sa*part)
            m.set_z_index(s["z_index"])
            if bounds_sink is not None:
                lo,hi=m.get_corner(np.array([-1,-1,0])),m.get_corner(np.array([1,1,0]))
                bounds_sink.append((oid,o["type"],[float(lo[0]),float(lo[1]),float(hi[0]),float(hi[1])]))
            result.append(m)
        return result
    return frame
