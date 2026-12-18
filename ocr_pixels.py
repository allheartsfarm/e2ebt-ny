"""Compare rendered pages outside explicitly approved edit regions."""
import math
import numpy as np
import flatform as flat

def verify_pixels(original, output, edits, zoom=2, padding=2):
    by_page={}
    for e in edits:
        by_page.setdefault(e["page"],[]).append(e["rect"])
    report=[]
    with flat.fitz.open(original) as a, flat.fitz.open(output) as b:
        if len(a)!=len(b):
            raise ValueError("Page count changed")
        for i,(p,q) in enumerate(zip(a,b),1):
            if p.rect!=q.rect or p.rotation!=q.rotation or p.rotation:
                raise ValueError("Unsupported or changed page geometry")
            def pixels(page):
                pix=page.get_pixmap(matrix=flat.fitz.Matrix(zoom,zoom),colorspace=flat.fitz.csRGB,alpha=False)
                return np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,3)
            x,y=pixels(p),pixels(q)
            changed=np.any(x!=y,axis=2)
            allowed=np.zeros(changed.shape,dtype=bool)
            for x0,y0,x1,y1 in by_page.get(i,[]):
                left=max(0,math.floor((x0-padding)*zoom))
                top=max(0,math.floor((y0-padding)*zoom))
                right=min(changed.shape[1],math.ceil((x1+padding)*zoom))
                bottom=min(changed.shape[0],math.ceil((y1+padding)*zoom))
                allowed[top:bottom,left:right]=True
            report.append({"page":i,"changed_inside":int(np.sum(changed & allowed)),
                           "changed_outside":int(np.sum(changed & ~allowed))})
    return {"passed":all(p["changed_outside"]==0 for p in report),"pages":report}
