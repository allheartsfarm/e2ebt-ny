"""Optional local document engines; outputs are evidence, never approved mappings."""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from ocr_pipeline import extract, digest
import flatform as flat

def commonforms(pdf, model):
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)/"detected.pdf"
        subprocess.run(["commonforms",str(pdf),str(out),"--model",model,
                        "--keep-existing-fields","--use-signature-fields"],check=True,timeout=3600)
        with flat.fitz.open(out) as doc:
            return [{"page":p.number+1,"rect":list(w.rect),"label":w.field_label or w.field_name or "",
                     "kind":w.field_type_string,"engine":model}
                    for p in doc for w in p.widgets() or []]

def docling(pdf):
    from docling.document_converter import DocumentConverter
    result=DocumentConverter().convert(Path(pdf))
    if getattr(result.status,"value",None)!="success":
        raise ValueError("Docling conversion incomplete")
    return result.document.export_to_dict()

def pdfplumber(pdf):
    import pdfplumber as lib
    with lib.open(pdf) as doc:
        return [{"page":p.page_number,"words":p.extract_words(),"tables":p.extract_tables()} for p in doc.pages]

def pypdf(pdf):
    from pypdf import PdfReader
    reader=PdfReader(pdf)
    return [{"page":i,"fields":[{"name":str(a.get_object().get("/T","")),
             "type":str(a.get_object().get("/FT","")),"rect":[float(v) for v in a.get_object().get("/Rect",[])]}
             for a in p.get("/Annots",[]) if a.get_object().get("/Subtype")=="/Widget"]}
             for i,p in enumerate(reader.pages,1)]

def collect(pdf,cache,engines,revision=None):
    data=extract(pdf,cache)
    evidence={}
    from ocr_engine_cache import cached
    def invoke(engine):
        if engine in ("FFDNet-L","FFDNet-S"):
            return commonforms(pdf,engine)
        elif engine in ("paddleocr","opencv"):
            from ocr_vision import paddle,opencv
            return paddle(pdf) if engine=="paddleocr" else opencv(pdf)
        elif engine=="docling":
            return docling(pdf)
        elif engine=="pdfplumber":
            return pdfplumber(pdf)
        elif engine=="pypdf":
            return pypdf(pdf)
        else:
            raise ValueError("Unknown engine")
    for engine in engines:
        evidence[engine]=cached(cache,data["sha256"],engine,revision,lambda:invoke(engine)) if revision else invoke(engine)
    if digest(pdf)!=data["sha256"]:
        raise ValueError("Input changed")
    return {"sha256":data["sha256"],"baseline":data,"evidence":evidence,"review_required":True}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("pdf")
    p.add_argument("--cache",required=True)
    p.add_argument("--output",required=True)
    p.add_argument("--engine",action="append",required=True,choices=["FFDNet-L","FFDNet-S","docling","pdfplumber","pypdf","paddleocr","opencv"])
    p.add_argument("--revision",required=True,help="Pinned engine and model configuration revision")
    a=p.parse_args()
    result=collect(a.pdf,a.cache,a.engine,a.revision)
    import os
    fd=os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f:
        json.dump(result,f,ensure_ascii=False)
if __name__=="__main__":
    main()
