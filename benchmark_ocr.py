"""Synthetic field detection benchmark; no applicant documents."""
import json,tempfile
from pathlib import Path
import fitz
from ocr_pipeline import extract
from ocr_reconcile import benchmark

def main():
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        pdf=root/"synthetic.pdf"
        truth=[]
        with fitz.open() as doc:
            for page_number in range(1,4):
                page=doc.new_page()
                for i in range(8):
                    y=60+i*65
                    page.insert_text((40,y),"Synthetic field "+str(i))
                    r=fitz.Rect(200,y-15,440,y+8)
                    w=fitz.Widget()
                    w.field_name=f"synthetic_{page_number}_{i}"
                    w.field_type=fitz.PDF_WIDGET_TYPE_TEXT
                    w.rect=r
                    page.add_widget(w)
                    truth.append({"page":page_number,"rect":list(r)})
            doc.save(pdf)
        data=extract(pdf,root/"cache")
        predictions=[dict(c,page=p["page"]) for p in data["pages"] for c in p["candidates"]]
        results={"fixture":"24 synthetic native text widgets","all_candidates":benchmark(predictions,truth),"native_widgets":benchmark([p for p in predictions if p["kind"]=="widget"],truth)}
        print(json.dumps(results,indent=2))
        Path("ocr-benchmark.json").write_text(json.dumps(results,indent=2))
        if results["native_widgets"]["recall"]!=1:
            raise SystemExit("Native widget recall regression")
if __name__=="__main__":
    main()
