"""Printed PDF fields that are encoded as text rather than vector shapes.

Discovery is evidence, never a completeness claim. Empty table cells and
formatted masks require separate review; no printed marks are erased.
"""
import re
import numpy as np
import pymupdf as fitz

MASK=re.compile(r"^[\s_()/.:\-]+$")
def ink_bounds(page,rect,zoom=4):
    pix=page.get_pixmap(matrix=fitz.Matrix(zoom,zoom),clip=rect,colorspace=fitz.csGRAY,alpha=False)
    a=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)
    yy,xx=np.nonzero(a<160)
    if not len(xx): return None
    return fitz.Rect((pix.x+xx.min())/zoom,(pix.y+yy.min())/zoom,(pix.x+xx.max()+1)/zoom,(pix.y+yy.max()+1)/zoom)

def detect(page,words):
    result=[]
    for w in words:
        token=w[4]
        if token!="☐" and not ("_" in token and MASK.fullmatch(token)):
            continue
        source=fitz.Rect(w[:4])
        ink=ink_bounds(page,source)
        if ink is None: continue
        nearby=[x for x in words if x is not w and abs((x[1]+x[3]-w[1]-w[3])/2)<7 and x[4]!="☐" and "_" not in x[4]]
        left=" ".join(x[4] for x in sorted(nearby,key=lambda x:x[0]) if source.x0-160<x[2]<=source.x0+1)
        right=[]
        last=source.x1
        for x in sorted((x for x in nearby if x[0]>=source.x1-1),key=lambda x:x[0]):
            if x[0]-last>(30 if not right else 10): break
            if any(y[4]=="☐" and source.x1<y[0]<x[0] and abs(y[1]-w[1])<5 for y in words): break
            right.append(x[4]);last=x[2]
        if token=="☐":
            kind="printed_check";rect=ink
        elif set(token)=={"_"}:
            kind="printed_line";rect=fitz.Rect(source.x0,ink.y0-13,source.x1,ink.y0-.5)
        else:
            kind="printed_mask";rect=source
        if rect.is_empty or not page.rect.contains(rect): continue
        result.append({"kind":kind,"rect":list(rect),"label":(" ".join(right) if token=="☐" else left),
                       "printed_token":token,"token_rect":list(source)})
    return result

def tables(page):
    """Retain detected cell geometry as evidence, not automatically mapped fields."""
    try:
        result=[]
        for t in page.find_tables().tables:
            rows=[]
            for row in t.rows:
                rows.append([list(c) if c is not None else None for c in row.cells])
            result.append({"bounds":list(t.bbox),"cells":rows,"text":t.extract(),"review_required":True})
        return {"tables":result,"error":None}
    except Exception as e:
        return {"tables":[],"error":type(e).__name__}

def source_matches(page,edit):
    r=fitz.Rect(edit["token_rect"])
    return any(w[4]==edit["printed_token"] and fitz.Rect(w[:4])==r for w in page.get_text("words"))

def write(page,edit):
    if not source_matches(page,edit): raise ValueError("Printed token no longer matches blank source")
    rect=fitz.Rect(edit["rect"])
    if edit["kind"]=="printed_check":
        if edit["answer_type"]!="boolean": raise ValueError("Printed checkbox requires boolean")
        if edit["value"]:
            pad=min(rect.width,rect.height)*.20
            page.draw_line(rect.tl+(pad,pad),rect.br-(pad,pad),color=(.05,.15,.4),width=.8)
            page.draw_line(fitz.Point(rect.x0+pad,rect.y1-pad),fitz.Point(rect.x1-pad,rect.y0+pad),color=(.05,.15,.4),width=.8)
    elif edit["kind"]=="printed_line":
        if edit["answer_type"]!="text" or page.get_textbox(rect).strip(): raise ValueError("Printed line not empty or wrong type")
        if not isinstance(edit["value"],str) or "\n" in edit["value"]: raise ValueError("Single-line field required")
        for size in (9,8,7,6.5):
            if fitz.get_text_length(edit["value"],fontname="helv",fontsize=size)<=rect.width-4:
                page.insert_text((rect.x0+2,rect.y1-2.5),edit["value"],fontname="helv",fontsize=size,color=(.05,.15,.4))
                return
        raise ValueError("Text does not fit printed line")
    else:
        raise ValueError("Formatted masks require a reviewed segment mapping")

def verify(original,output,edit):
    rect=fitz.Rect(edit["rect"])
    if edit["kind"]=="printed_check":
        a=original.get_pixmap(matrix=fitz.Matrix(4,4),clip=rect,alpha=False).samples
        b=output.get_pixmap(matrix=fitz.Matrix(4,4),clip=rect,alpha=False).samples
        return (a!=b)==edit["value"]
    return source_matches(output,edit) and " ".join(edit["value"].split()) in " ".join(output.get_textbox(rect).split())
