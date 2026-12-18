"""Local PaddleOCR text and OpenCV choice-box evidence adapters."""
import tempfile
from pathlib import Path
import flatform as flat

def paddle(pdf):
    from paddleocr import PaddleOCR
    engine=PaddleOCR(use_doc_orientation_classify=False,use_doc_unwarping=False,use_textline_orientation=False)
    pages=[]
    with tempfile.TemporaryDirectory() as d, flat.fitz.open(pdf) as doc:
        for p in doc:
            if p.rotation:
                raise ValueError("Rotated page requires normalization")
            pix=p.get_pixmap(matrix=flat.fitz.Matrix(2,2),alpha=False)
            path=Path(d)/"page.png"
            pix.save(path)
            words=[]
            for result in engine.predict(str(path)):
                data=result.json["res"]
                for text,score,poly in zip(data["rec_texts"],data["rec_scores"],data["rec_polys"]):
                    xs=[float(v[0])/2 for v in poly]
                    ys=[float(v[1])/2 for v in poly]
                    words.append({"text":text,"confidence":float(score),"rect":[min(xs),min(ys),max(xs),max(ys)]})
            pages.append({"page":p.number+1,"words":words})
    return pages

def opencv(pdf):
    import cv2
    import numpy as np
    fields=[]
    with flat.fitz.open(pdf) as doc:
        for p in doc:
            if p.rotation:
                raise ValueError("Rotated page requires normalization")
            pix=p.get_pixmap(matrix=flat.fitz.Matrix(3,3),colorspace=flat.fitz.csGRAY,alpha=False)
            gray=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)
            binary=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)[1]
            contours,_=cv2.findContours(binary,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                x,y,w,h=cv2.boundingRect(contour)
                if not (15<=w<=90 and 15<=h<=90 and .8<=w/h<=1.25):
                    continue
                approx=cv2.approxPolyDP(contour,.04*cv2.arcLength(contour,True),True)
                if len(approx)!=4 or not cv2.isContourConvex(approx):
                    continue
                fields.append({"page":p.number+1,"rect":[x/3,y/3,(x+w)/3,(y+h)/3],
                               "kind":"choice_candidate","label":"","engine":"opencv"})
    return fields
