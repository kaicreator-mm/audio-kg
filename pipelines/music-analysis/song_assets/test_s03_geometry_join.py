import random,unittest
from s03_geometry_join import pairs
def naive(a,b):
    return [(i,j) for i,(s,e) in enumerate(a) for j,(x,y) in enumerate(b) if (s<=x<e if y is None else max(s,x)<min(e,y))]
class Tests(unittest.TestCase):
    def test_points_and_touching(self):
        a=[(3,9),(0,3),(4,5)];b=[(3,None),(9,None),(0,3),(1,6),(4,None)]
        self.assertEqual(pairs(a,b)[0],naive(a,b))
    def test_nonmonotonic_end(self):
        a=[(0,100),(1,2),(3,99),(2,4),(99,100)]
        b=[(30,40),(1,5),(3,None),(99,None),(2,3),(0,1)]
        self.assertEqual(pairs(a,b)[0],naive(a,b))
    def test_randomized(self):
        r=random.Random(9281)
        for _ in range(80):
            a=[(x:=r.randrange(100),x+r.randrange(1,30)) for _ in range(30)]
            b=[(x:=r.randrange(100),None if r.randrange(3)==0 else x+r.randrange(1,40)) for _ in range(70)]
            self.assertEqual(pairs(a,b)[0],naive(a,b))
    def test_budget(self):
        with self.assertRaises(ValueError):pairs([(0,8)],[(0,None),(1,None)],max_checks=1)
        with self.assertRaises(ValueError):pairs([(3,3)],[])
