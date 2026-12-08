import unittest
from core.decision_engine.validated import evaluate
class TestValidated(unittest.TestCase):
 def test_currency_unit(self):
  e={'op':'ge','field':'revenue','value':100,'currency':'EUR','unit':'year'}
  self.assertEqual(evaluate(e,{'revenue':{'value':200,'currency':'USD','unit':'year'}}),'unknown')
  self.assertEqual(evaluate(e,{'revenue':{'value':200,'currency':'EUR','unit':'year'}}),'satisfied')
 def test_validity(self):
  e={'op':'eq','field':'cert','value':True,'valid_at':'2025-01-01'}
  self.assertEqual(evaluate(e,{'cert':{'value':True}}),'unknown')
  self.assertEqual(evaluate(e,{'cert':{'value':True,'valid_from':'2020-01-01','valid_until':'2024-12-31'}}),'not_satisfied')
 def test_scope_and_or(self):
  a={'op':'eq','field':'x','value':True,'scope':{'lot':'L1'}}
  self.assertEqual(evaluate(a,{'x':{'value':True}},scope={'lot':'L2'}),'unknown')
  self.assertEqual(evaluate({'op':'or','args':[a,{'op':'eq','field':'z','value':True}]},{'z':{'value':True}}),'satisfied')
 def test_not_applicable(self):
  self.assertEqual(evaluate({'op':'eq','field':'x','value':True,'applicable':False},{}),'not_applicable')
if __name__=='__main__':unittest.main()

class TestSourceEvidence(unittest.TestCase):
 def test_no_source_does_not_pass(self):
  from core.decision_engine.validated import assess_requirement
  req={'expression':{'op':'eq','field':'x','value':True}}
  self.assertEqual(assess_requirement(req,{'x':{'value':True}})['status'],'unknown')
