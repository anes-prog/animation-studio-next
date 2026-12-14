import unittest
from animation_studio.engines.registry import scene_engine,scene_capability_snapshot
from animation_studio.engines.router import engine_entry,field_spec,bind_physics
from animation_studio.media.probe import MediaError

class SceneRouterTests(unittest.TestCase):
    def test_defaults_and_strict_routes(self):
        entry=dict(job_file="a.json",job_sha256="0"*64,phrases=[],oracle={},event_anchors=[])
        self.assertEqual(engine_entry(entry).id,"manim_ce")
        self.assertEqual(engine_entry({**entry,"engine":"pycairo"}).id,"pycairo")
        with self.assertRaises(ValueError):engine_entry({**entry,"engine":"arbitrary"})
        with self.assertRaises(MediaError):engine_entry({**entry,"engine":"vtk_3d"})
        self.assertEqual(engine_entry({"engine":"vtk_3d","scene_id":"s","engine_spec":{},"phrases":[]}).id,"vtk_3d")
        self.assertEqual(len(scene_capability_snapshot()["engines"]),4)
    def test_vtk_audio_grid(self):
        spec={"schema_version":1,"field":"inverse_cube","strength":1.25,"radii":[1.25,2.25],"camera_arc_deg":[-45,55]}
        self.assertEqual(field_spec(spec,450)["frames"],450)
        with self.assertRaises(MediaError):field_spec(spec,60)
        with self.assertRaises(MediaError):field_spec({**spec,"frames":450},450)
    def test_physics_rejects_authored_motion(self):
        spec={"kind":"ideal_nonlinear_pendulum","group_id":"g","length_m":2,"gravity_m_s2":9.81,"angle_rad":.2,"velocity_rad_s":0}
        with self.assertRaises(MediaError):bind_physics({"events":[{"op":"move"}]},spec,450)
