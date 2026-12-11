"""Original development experiments, not production templates or an adapter."""
import numpy as np
from manim import (Scene, Square, Circle, Transform, Text, Line, Dot,
                   VMobject, ValueTracker, config, linear)

config.frame_width = 9
config.frame_height = 16
BACKGROUND = "#101827"
CYAN = "#00E5FF"
GOLD = "#FFCA55"
FONT = "DejaVu Sans"

def label(text, y, size):
    return Text(text, font=FONT, font_size=size, color="#E6EDF6").move_to([0,y,0])

class MorphStudy(Scene):
    def construct(self):
        self.camera.background_color = BACKGROUND
        heading = label("Geometry in motion", 4.8, 36)
        note = label("Square to circle", -4.6, 28)
        shape = Square(side_length=3.0, stroke_width=0, fill_color=CYAN, fill_opacity=1)
        target = Circle(radius=1.5, stroke_width=0, fill_color=CYAN, fill_opacity=1)
        self.add(heading, note, shape)
        self.play(Transform(shape, target), run_time=4, rate_func=linear)
        if shape is not self.mobjects[-1]:
            raise RuntimeError("Morph lost source object identity")

class WaveStudy(Scene):
    def construct(self):
        self.camera.background_color = BACKGROUND
        self.add(label("A traveling wave",4.8,36), label("Phase changes with time", -4.6,28))
        axis_x = Line([-3.6,0,0],[3.6,0,0], color="#708099",stroke_width=2)
        axis_y = Line([0,-2.1,0],[0,2.1,0], color="#708099",stroke_width=2)
        self.add(axis_x,axis_y)
        phase = ValueTracker(0.0)
        xs = np.linspace(-3.3,3.3,181)
        def points():
            ys = 1.4*np.sin(np.pi*xs/3.3-phase.get_value())
            return np.column_stack((xs,ys,np.zeros_like(xs)))
        curve = VMobject(color=CYAN, stroke_width=6)
        curve.set_points_as_corners(points())
        marker = Dot([0,0,0],radius=0.16,color=GOLD,stroke_width=0)
        # Each changed object owns its updater; no cross-object mutation.
        curve.add_updater(lambda m: m.set_points_as_corners(points()))
        marker.add_updater(lambda m: m.move_to([0,-1.4*np.sin(phase.get_value()),0]))
        self.add(phase,curve,marker)
        self.play(phase.animate.set_value(2*np.pi),run_time=4,rate_func=linear)
        curve.clear_updaters()
        marker.clear_updaters()
