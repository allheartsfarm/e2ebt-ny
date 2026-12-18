# Optional local engines

Install CommonForms in an isolated environment (`pipx install commonforms`). Install Docling, pdfplumber and pypdf in a dedicated Python environment with the existing pipeline dependencies. Review dependency and model licenses before deployment. Do not use hosted inference for private forms.

`python ocr_engines.py blank.pdf --cache /private/cache --output /private/evidence.json --engine FFDNet-L --engine FFDNet-S --engine docling --engine pdfplumber --engine pypdf`

Evidence is not yet merged into the review inventory. External engine results are not yet cached; baseline extraction is cached. PaddleOCR, OpenCV, SpiffWorkflow, Label Studio, Docassemble and Surya remain evaluation candidates. No upstream code was copied. Runtime tests and dependency locking remain required.
