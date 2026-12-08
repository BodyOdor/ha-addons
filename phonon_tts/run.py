#!/usr/bin/env python3
"""Add-on entry: read /data/options.json, announce Wyoming discovery to HA, then exec phonon_wyoming.py
with the same arguments the Mini's phonon-tts container uses."""
import json, os, socket, sys, urllib.request
o = json.load(open("/data/options.json"))
tok = os.environ.get("SUPERVISOR_TOKEN")
if tok:
    try:
        host = socket.gethostname()  # add-on hostname, e.g. local-phonon-tts
        body = json.dumps({"service": "wyoming", "config": {"uri": f"tcp://{host}:10200"}}).encode()
        r = urllib.request.Request("http://supervisor/discovery", data=body, method="POST",
                                   headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
        print("discovery:", urllib.request.urlopen(r, timeout=10).status, flush=True)
    except Exception as e:
        print("discovery failed:", e, flush=True)
args = ["python3", "-u", "/app/phonon_wyoming.py", "--uri", "tcp://0.0.0.0:10200",
        "--ollama", o["ollama"], "--model", o["model"], "--voice", o["voice"],
        "--fallback", o["fallback"], "--keepwarm", str(o["keepwarm"]), "--timeout", str(o["timeout"])]
os.execvp(args[0], args)
