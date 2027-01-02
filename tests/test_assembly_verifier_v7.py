import json, os, unittest
from unittest.mock import patch
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
import assembly_verifier_v7 as v

class VerifierTests(unittest.TestCase):
 def setUp(self):
  self.key=ed25519.Ed25519PrivateKey.generate()
  self.pub=self.key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
  self.payload={"protocol":v.PROTOCOL,"schema":"witness/2","verifier_role":"EXECUTOR_2","verifier_id":"test","commit_sha":"abc","run_id":"1","tact_version":"test","created_at_utc":"2027-01-02T00:00:00Z","verdicts":[{"status":"PASS"}]}
  d,s=v.sign_payload(self.payload,self.key)
  self.doc={"claim":v.CLAIM,"evidence_sha256":d,"verifier":{"role":"EXECUTOR_2","id":"test","public_key_ed25519":self.pub},"signature_ed25519":s.hex(),"payload":self.payload}
 def test_valid(self): self.assertTrue(v.verify_signed_verdict(self.doc,self.pub,"test"))
 def test_no_trust_root(self):
  with self.assertRaisesRegex(ValueError,"Доверенный"): v.verify_signed_verdict(self.doc,"","test")
 def test_payload_tamper(self):
  d=json.loads(json.dumps(self.doc)); d["payload"]["commit_sha"]="evil"
  with self.assertRaisesRegex(ValueError,"evidence_sha256"): v.verify_signed_verdict(d,self.pub,"test")
 def test_self_asserted_key_not_trusted(self):
  other=ed25519.Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
  d=json.loads(json.dumps(self.doc)); d["verifier"]["public_key_ed25519"]=other
  with self.assertRaisesRegex(ValueError,"trust anchor"): v.verify_signed_verdict(d,self.pub,"test")
 def test_wrong_trust_root(self):
  other=ed25519.Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
  with self.assertRaisesRegex(ValueError,"trust anchor"): v.verify_signed_verdict(self.doc,other,"test")
 def test_bad_signature(self):
  d=json.loads(json.dumps(self.doc)); d["signature_ed25519"]="00"*64
  with self.assertRaisesRegex(ValueError,"Подпись"): v.verify_signed_verdict(d,self.pub,"test")
 def test_wrong_trusted_identity_rejected(self):
  with self.assertRaisesRegex(ValueError,"ID исполнителя"): v.verify_signed_verdict(self.doc,self.pub,"not-test")
 def test_nan_rejected(self):
  with self.assertRaises(ValueError): v.canonical_payload_bytes({"x":float("nan")})
 def test_nonzero_command_is_fail(self):
  fake=type("P",(),{"returncode":9,"stdout":"bad"})()
  with patch.object(v.subprocess,"run",return_value=fake): self.assertEqual(v.run_check("x",["false"])["status"],"FAIL")
 def test_timeout_is_fail(self):
  from subprocess import TimeoutExpired
  with patch.object(v.subprocess,"run",side_effect=TimeoutExpired(["slow"],1)):
   self.assertEqual(v.run_check("x",["slow"])["reason"],"TIMEOUT")
 def test_missing_private_key(self):
  with patch.dict(os.environ,{},clear=True):
   with self.assertRaises(RuntimeError): v.load_private_key()
if __name__=="__main__": unittest.main()
