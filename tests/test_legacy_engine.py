import unittest
from core.decision_engine.engine import evaluate,assess
class EngineTest(unittest.TestCase):
 def test_and_unknown(self):
  e={'op':'and','args':[{'op':'eq','field':'a','value':True},{'op':'eq','field':'b','value':True}]}
  self.assertIsNone(evaluate(e,{'a':True}));self.assertFalse(evaluate(e,{'a':False}));self.assertTrue(evaluate(e,{'a':True,'b':True}))
 def test_or_cert_equivalence(self):
  e={'op':'or','args':[{'op':'eq','field':'iso','value':True},{'op':'eq','field':'equivalent_accepted','value':True}]}
  self.assertTrue(evaluate(e,{'iso':False,'equivalent_accepted':True}));self.assertIsNone(evaluate(e,{'iso':False}));self.assertFalse(evaluate(e,{'iso':False,'equivalent_accepted':False}))
 def test_numeric(self):
  self.assertFalse(evaluate({'op':'gt','field':'revenue','value':650000},{'revenue':650000}));self.assertTrue(evaluate({'op':'gt','field':'revenue','value':650000},{'revenue':650001}));self.assertIsNone(evaluate({'op':'ge','field':'revenue','value':3},{'revenue':'n/a'}));self.assertIsNone(evaluate({'op':'ge','field':'revenue','value':3},{'revenue':True}))
 def test_unknown_expression_and_optional(self):
  r=[{'id':'a','mandatory':'mandatory','expression':None},{'id':'b','mandatory':'unclear','expression':{'op':'eq','field':'a','value':True}}];self.assertEqual(assess(r,{})['unknown'],['a']);self.assertEqual(assess(r,{})['nonmandatory'],['b'])
 def test_not_contains(self):
  self.assertTrue(evaluate({'op':'contains','field':'skills','value':'python'},{'skills':['python']}));self.assertIsNone(evaluate({'op':'not','arg':{'op':'eq','field':'x','value':1}},{}))
 def test_empty_logic(self):
  self.assertIsNone(evaluate({'op':'and','args':[]},{}));self.assertIsNone(evaluate({'op':'or','args':[]},{}))
if __name__=='__main__':unittest.main()
