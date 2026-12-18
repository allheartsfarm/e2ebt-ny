"""Encrypted, revision-checked private case snapshots for local deployments.

Keys are provided by the authorized host, never collected in chat. No repo
storage, plaintext logs, cloud synchronization or recovery promises.
"""
import os,json,tempfile,fcntl
from pathlib import Path
from cryptography.fernet import Fernet

class Store:
    def __init__(self,root,key,repository=None):
        self.root=Path(root).expanduser().resolve()
        repository=Path(repository or Path(__file__).resolve().parents[2]).resolve()
        if self.root==repository or repository in self.root.parents:
            raise ValueError("case store must be outside repository")
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        if self.root.stat().st_mode & 0o077: raise ValueError("private directory permissions required")
        self.crypto=Fernet(key)
    def path(self,alias):
        if not alias or len(alias)>80 or not all(c.isascii() and (c.isalnum() or c in "-_") for c in alias): raise ValueError("invalid opaque case alias")
        return self.root/(alias+".enc")
    def load(self,alias):
        p=self.path(alias)
        if not p.exists(): return None
        if p.is_symlink() or p.stat().st_mode & 0o077: raise ValueError("unsafe case file")
        return json.loads(self.crypto.decrypt(p.read_bytes()))
    def save(self,alias,value,expected_revision):
        p=self.path(alias)
        fd=os.open(str(p)+".lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX)
            old=self.load(alias)
            if (old["revision"] if old else None)!=expected_revision: raise ValueError("stale revision")
            if value.get("revision")!=(0 if old is None else expected_revision+1) or value.get("case")!=alias: raise ValueError("case or revision mismatch")
            data=self.crypto.encrypt(json.dumps(value,separators=(",",":")).encode())
            f,tmp=tempfile.mkstemp(dir=self.root)
            try:
                with os.fdopen(f,"wb") as out: out.write(data);out.flush();os.fsync(out.fileno())
                os.replace(tmp,p)
            finally:
                if os.path.exists(tmp): os.unlink(tmp)
        finally: os.close(fd)
