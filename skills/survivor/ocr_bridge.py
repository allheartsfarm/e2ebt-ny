"""Connect the canonical form catalog to the existing private OCR workflow."""
from pathlib import Path
import sys
import importlib.util
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
s=importlib.util.spec_from_file_location("survivor_compiler",Path(__file__).with_name("compile.py"))
C=importlib.util.module_from_spec(s);s.loader.exec_module(C)
def prepare(form_id,pdf,cache,scope,review=None,answers=None,output=None,evidence=None):
    if not all(scope.get(k) is True for k in ("identity_verified","consent_current","channel_safe")) or form_id not in scope.get("forms",[]):
        raise ValueError("form not authorized")
    form=next(f for f in C.compile_model()["forms"] if f["id"]==form_id)
    if form["role"]!="survivor": return {"state":"provider_required","form":form_id}
    for v in (pdf,cache,output):
        if v is not None:
            p=Path(v).resolve()
            if p==ROOT or ROOT in p.parents: raise ValueError("private files must remain outside repository")
    from ocr_run import run
    return run(pdf,cache,review=review,answers=answers,output=output,evidence=evidence)
