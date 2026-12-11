"""Original synthetic R01.02 smoke: translation + text, no private content."""
from manim import BLUE, BLACK, Circle, Line, Scene, Text, config, linear

# Explicit logical 9:16 frame, not just pixel aspect.
config.frame_width = 9
config.frame_height = 16

class Pilot(Scene):
    def construct(self):
        self.camera.background_color = BLACK
        guide = Line([-3, -1.5, 0], [3, -1.5, 0], color="#555555")
        label = Text("Continuous motion", font="DejaVu Sans", font_size=36)
        label.move_to([0, 3, 0])
        dot = Circle(radius=0.55, color="#00E5FF", fill_color="#00E5FF",
                     fill_opacity=1, stroke_width=0).move_to([-2.8, 0, 0])
        self.add(guide, label, dot)
        self.play(dot.animate.move_to([2.8, 0, 0]),
                  run_time=2, rate_func=linear)
