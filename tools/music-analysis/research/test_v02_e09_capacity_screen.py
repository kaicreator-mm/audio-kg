import unittest
from v02_e09_capacity_screen import member_set
class Tests(unittest.TestCase):
 def test_exact(self):member_set([dict(ordinal=1),dict(ordinal=2)],[2,1])
 def test_refuse(self):
  for rows,expected in (([dict(ordinal=1),dict(ordinal=1)],[1]),([dict(ordinal=1)],[1,2]),([dict(ordinal=3)],[1])):
   with self.assertRaises(ValueError):member_set(rows,expected)
