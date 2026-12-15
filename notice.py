"""Offline notice review. Output is sensitive. Verify against the original before recording."""
import json,sys,re
def extract(path):
    import fitz
    with fitz.open(path) as pdf:
        if pdf.needs_pass or not pdf.is_pdf:raise ValueError('Review document privately')
        for i,p in enumerate(pdf):
            text=p.get_text(sort=True)
            if len(text.strip())<40:yield {'page':i+1,'review':'Inspect image or OCR before using'};continue
            for line in text.splitlines():
                if re.search(r'\b(due|deadline|return|hearing|appeal|effective|appointment|fax|provide|by|denied|required|interview|submit|decision)\b',line,re.I):
                    line=re.sub(r'\b\d{3}[- ]?\d{2}[- ]?\d{4}\b|\b\d{7,}[A-Za-z]?\b','[private]',line)
                    yield dict(page=i+1,candidate=line.strip()[:240])
if __name__=='__main__':print(json.dumps(list(extract(sys.argv[1])),indent=2))
