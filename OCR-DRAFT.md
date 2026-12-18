# Review-gated OCR draft

Run `python3 ocr_draft.py PDF CACHE REVIEW ANSWERS OUTPUT` with private paths. Answers are keyed by semantic key and contain value, source and confirmed. Review decisions may specify condition with key and equals. Only confirmed applicant text and flat boolean checkboxes are supported; other fields remain manual or fail closed. Output is a draft, never a completed application. BPMN is a descriptive model, not yet compiled or executed. Automated source retrieval, full pixel comparison and integration tests remain outstanding.
