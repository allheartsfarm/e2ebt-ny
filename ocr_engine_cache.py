"""Private versioned engine cache with process-level locking on POSIX."""
import hashlib
import json
import os
import tempfile
from pathlib import Path
import fcntl

def cached(cache,sha,engine,revision,produce):
    if not revision:
        raise ValueError("Explicit engine/model revision required")
    identity={"sha256":sha,"engine":engine,"revision":revision,"schema":1}
    key=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    root=Path(cache)/"engines"
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    target=root/(key+".json")
    fd=os.open(root/(key+".lock"),os.O_CREAT|os.O_RDWR,0o600)
    with os.fdopen(fd,"w") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if target.exists():
            record=json.loads(target.read_text())
            if record["identity"]!=identity:
                raise ValueError("Cache identity mismatch")
            return record["result"]
        result=produce()
        temp=None
        try:
            with tempfile.NamedTemporaryFile(mode="w",dir=root,delete=False) as f:
                temp=f.name
                json.dump({"identity":identity,"result":result},f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp,target)
        finally:
            if temp and os.path.exists(temp):
                os.unlink(temp)
        return result
