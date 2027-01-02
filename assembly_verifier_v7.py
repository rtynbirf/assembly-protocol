#!/usr/bin/env python3
"""Fail-closed Assembly v7 evidence; signatures do not establish executor independence."""
import argparse, datetime, hashlib, json, os, subprocess, sys
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
CLAIM="ASSEMBLY_PROTOCOL_V7_EXECUTOR_2_VERDICT"
PROTOCOL="ASSEMBLY-PROTOCOL-V7"

def canonical_payload_bytes(payload):
    if not isinstance(payload,dict): raise TypeError("payload must be an object")
    return json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()

def load_private_key():
    raw=os.getenv("VERIFIER2_ED25519_PRIVATE_KEY","").strip()
    if not raw: raise RuntimeError("VERIFIER2_ED25519_PRIVATE_KEY отсутствует; подпись запрещена")
    try: key=bytes.fromhex(raw)
    except ValueError as exc: raise RuntimeError("Приватный ключ должен быть hex") from exc
    if len(key)!=32: raise RuntimeError("Ed25519 private key должен содержать 32 байта")
    return ed25519.Ed25519PrivateKey.from_private_bytes(key)

def run_check(check_id,command,cwd="."):
    try:
        p=subprocess.run(command,cwd=cwd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300,check=False)
        return {"check_id":check_id,"status":"PASS" if p.returncode==0 else "FAIL","exit_code":p.returncode,"command":command,"output":(p.stdout or "")[-12000:]}
    except subprocess.TimeoutExpired: return {"check_id":check_id,"status":"FAIL","reason":"TIMEOUT","command":command}
    except OSError as exc: return {"check_id":check_id,"status":"FAIL","reason":"EXECUTION_ERROR","command":command,"output":str(exc)}

def run_verification_checks(repo_dir="."):
    root=str(Path(repo_dir).resolve()); py=sys.executable
    return [run_check("COMPILEALL",[py,"-m","compileall","-q","."],root),
            run_check("UNIT_TESTS",[py,"-m","unittest","discover","-s","tests","-p","test_*.py","-v"],root),
            run_check("COMPENDIUM",[py,"compendium_run.py"],root),
            run_check("PROTOCOL_FSM",[py,"protocol_fsm.py"],root)]

def sign_payload(payload,key):
    digest=hashlib.sha256(canonical_payload_bytes(payload)).hexdigest()
    return digest,key.sign(digest.encode("ascii"))

def build_and_sign_assembly_verdict(commit_sha,run_id,tact_ver="v11.84",repo_dir="."):
    key=load_private_key(); checks=run_verification_checks(repo_dir)
    payload={"protocol":PROTOCOL,"schema":"witness/2","verifier_role":"EXECUTOR_2",
      "verifier_id":os.getenv("VERIFIER2_ID","executor-2"),"commit_sha":commit_sha,"run_id":str(run_id),
      "tact_version":tact_ver,"created_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
      "verdicts":checks,"certification_boundary":"SINGLE_EXECUTOR_EVIDENCE_ONLY"}
    digest,sig=sign_payload(payload,key)
    pub=key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
    return {"claim":CLAIM,"evidence_sha256":digest,"verifier":{"role":"EXECUTOR_2","id":payload["verifier_id"],"public_key_ed25519":pub},"signature_ed25519":sig.hex(),"payload":payload}

def verify_signed_verdict(verdict,trusted_public_key_hex,trusted_verifier_id):
    if not trusted_public_key_hex or not trusted_verifier_id: raise ValueError("Доверенный публичный ключ и ID исполнителя обязательны")
    if not isinstance(verdict,dict) or verdict.get("claim")!=CLAIM: raise ValueError("Неизвестный формат")
    payload=verdict.get("payload"); who=verdict.get("verifier") or {}
    if not isinstance(payload,dict) or payload.get("protocol")!=PROTOCOL or payload.get("verifier_role")!="EXECUTOR_2": raise ValueError("Некорректный payload/роль")
    if who.get("role")!="EXECUTOR_2" or who.get("id")!=payload.get("verifier_id"): raise ValueError("Идентичность не совпадает с payload")
    if payload.get("verifier_id")!=trusted_verifier_id: raise ValueError("ID исполнителя не совпадает с внешним trust anchor")
    try: trusted=bytes.fromhex(trusted_public_key_hex); declared=bytes.fromhex(who.get("public_key_ed25519","")); sig=bytes.fromhex(verdict.get("signature_ed25519",""))
    except (TypeError,ValueError) as exc: raise ValueError("Некорректное hex-поле") from exc
    if len(trusted)!=32 or len(sig)!=64: raise ValueError("Некорректная длина ключа/подписи")
    if declared!=trusted: raise ValueError("Ключ вердикта не совпадает с внешним trust anchor")
    digest=hashlib.sha256(canonical_payload_bytes(payload)).hexdigest()
    if verdict.get("evidence_sha256")!=digest: raise ValueError("evidence_sha256 не совпадает с payload")
    try: ed25519.Ed25519PublicKey.from_public_bytes(trusted).verify(sig,digest.encode("ascii"))
    except InvalidSignature as exc: raise ValueError("Подпись Ed25519 недействительна") from exc
    return True

def main():
    p=argparse.ArgumentParser(); p.add_argument("--commit",required=True); p.add_argument("--run-id",required=True); p.add_argument("--out",required=True); p.add_argument("--tact",default="v11.84"); p.add_argument("--repo-dir",default="."); a=p.parse_args()
    try:
        doc=build_and_sign_assembly_verdict(a.commit,a.run_id,a.tact,a.repo_dir)
        Path(a.out).write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        if any(x["status"]!="PASS" for x in doc["payload"]["verdicts"]): return 1
        print("Подписано свидетельство одного исполнителя; ZAPLAT-6 не сертифицирован."); return 0
    except Exception as exc: print("[ERROR]",exc,file=sys.stderr); return 1
if __name__=="__main__": raise SystemExit(main())
