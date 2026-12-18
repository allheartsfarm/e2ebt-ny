# OCR pipeline foundation

Run `python3 ocr_pipeline.py BLANK.pdf --cache /private/cache` outside the repository. The cache contains extracted text and may contain personal data. Never commit it. Add `--review /private/review.json` to audit candidate dispositions and explicit page review. This is a review-only gate, not proof of exhaustive detection or permission to fill. Rotated pages, mixed raster/vector pages, semantic dependencies, answer provenance, BPMN integration and output verification need further work. Run `python3 -m unittest test_ocr_pipeline` and `npm test` before merging.
