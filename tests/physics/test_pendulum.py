import math
import unittest
from animation_studio.simulation.pendulum import Pendulum,solve,rotation_events,independent_verlet


class PendulumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=Pendulum()
        cls.r=solve(cls.p)

    def test_oracle_and_time_grid(self):
        r=self.r
        self.assertEqual(r["shape"],[481,4])
        self.assertEqual([x[0] for x in r["rows"]],list(range(481)))
        self.assertLess(r["oracle"]["max_angle_error_rad"],1e-4)
        self.assertLess(r["oracle"]["max_specific_energy_drift_J_kg"],1e-7)
        self.assertLess(min(x[1] for x in r["rows"]),-.49)
        self.assertAlmostEqual(r["rows"][0][1],.5)

    def test_zero_equilibrium_and_symmetry(self):
        eq=independent_verlet(Pendulum(angle_rad=0))
        self.assertTrue(all(x==(0,0) for x in eq))
        negative=independent_verlet(Pendulum(angle_rad=-.5))
        positive=independent_verlet(self.p)
        self.assertTrue(all(abs(a+c)<1e-12 and abs(b+d)<1e-12 for (a,b),(c,d) in zip(positive,negative)))

    def test_generic_event_binding(self):
        events,error=rotation_events(self.r)
        self.assertEqual(len(events),120)
        self.assertEqual(events[0]["start_frame"],0)
        self.assertEqual(events[-1]["end_frame"],480)
        for a,b in zip(events,events[1:]):
            self.assertEqual(a["end_frame"],b["start_frame"])
            self.assertEqual(a["params"]["to"],b["params"]["from"])
        self.assertLess(error*2.8*120,2)
        with self.assertRaises(ValueError):
            rotation_events(self.r,1)

    def test_input_bounds(self):
        for p in (Pendulum(length_m=0),Pendulum(frames=601),Pendulum(angle_rad=math.nan),Pendulum(gravity_m_s2=True)):
            with self.subTest(p=p),self.assertRaises(ValueError):
                p.validate()


if __name__=="__main__":
    unittest.main()
