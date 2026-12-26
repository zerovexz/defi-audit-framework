"""Ensure reviewed observation plans cannot inject source or leak expected values."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import package_observer as observer
from foundation import Blocked


class PackageObserverTests(unittest.TestCase):
    def setUp(self):
        self.request={"contract":"Book","entry":"contracts/Book.sol","targets":{"cash":"cash()"},
                      "steps":[{"id":"paid","method":"advance(uint256)","args":[5]}]}
        self.rows=[
            {"at":"opening","method":"balance(uint256)","target":"cash","args":[0],"unit":"cash-unit","expected":100},
            {"at":"paid","method":None,"target":"main","args":[],"unit":"status","expected":1},
        ]

    def test_numeric_expectations_do_not_enter_the_recorder(self):
        altered=deepcopy(self.rows)
        altered[0]["expected"]=987
        self.assertEqual(observer.recorder(self.request,self.rows),observer.recorder(self.request,altered))
        self.assertIn('abi.encodeWithSignature("balance(uint256)", uint256(0))',observer.recorder(self.request,self.rows))

    def test_non_numeric_or_inconsistent_call_is_rejected(self):
        for signature,args in (("transfer(address)",[1]),("run(); injected()",[]),("advance(uint256)",[]),
                               ("advance(uint256)",[True]),("advance(uint256)",[-1])):
            with self.subTest(signature=signature,args=args),self.assertRaises(Blocked):
                observer.call(signature,args)

    def test_outcome_requires_a_real_assigned_call(self):
        self.rows[1]["at"]="opening"
        with self.assertRaisesRegex(Blocked,"observer_outcome_binding"):
            observer.recorder(self.request,self.rows)

    def test_a_step_without_an_outcome_cannot_be_approved(self):
        with self.assertRaisesRegex(Blocked,"observer_step_outcome_missing"):
            observer.recorder(self.request,self.rows[:1])
