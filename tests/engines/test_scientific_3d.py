import unittest,math
from animation_studio.engines.scientific_3d import validate_spec,field_rows,camera_position

class Scientific3DTests(unittest.TestCase):
    def spec(self):
        return {"schema_version":1,"field":"inverse_square","strength":1,"radii":[1.25,2.5],"camera_arc_deg":[-55,55],"frames":120}
    def test_two_fields(self):
        for kind,power in (("inverse_square",2),("inverse_cube",3)):
            s=self.spec();s["field"]=kind;s["strength"]=1.5
            rows=field_rows(s);self.assertEqual(len(rows),28)
            self.assertAlmostEqual(math.hypot(*rows[0]["vector"])/math.hypot(*rows[14]["vector"]),2**power)
            for row in rows:
                self.assertAlmostEqual(math.hypot(*row["vector"]),1.5/row["radius"]**power)
                self.assertLess(sum(a*b for a,b in zip(row["position"],row["vector"])),0)
    def test_camera(self):
        s=self.spec();self.assertNotEqual(camera_position(s,0),camera_position(s,119))
        with self.assertRaises(ValueError):camera_position(s,120)
    def test_reject_unbounded(self):
        for k,v in (("frames",100000),("strength",float("nan")),("field","exec"),("radii",[0,2.5]),("camera_arc_deg",[0,1])):
            s=self.spec();s[k]=v
            with self.assertRaises(ValueError):validate_spec(s)
        s=self.spec();s["code"]="print(1)"
        with self.assertRaises(ValueError):validate_spec(s)
