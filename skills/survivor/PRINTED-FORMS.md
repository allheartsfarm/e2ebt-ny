# Printed fields on flat court forms

The baseline extractor now retains native printed checkbox glyphs, underscore lines, formatted masks and table geometry alongside the existing vector/raster/native widget candidates. Cache schema v3 invalidates old inventories once. All candidates, including overlapping guesses, still require review. A plain printed line or checkbox can be filled by the existing review-gated draft renderer; formatted dates and phone masks need reviewed segment mappings. Table evidence is not proof that every blank cell is a field.

The six-page UCS-FC8-2 (05/2025) questionnaire is embedded in the canonical survivor BPMN; it covers the numbered sections and conditional categories. Use the actual blank version privately, not any applicant attachment in the repo.

```sh
python3 ocr_review.py /private/blank.pdf /private/cache /private/review.json /private/preview.pdf
python3 skills/survivor/compile.py questions protection pr_form
python3 ocr_run.py /private/blank.pdf --cache /private/cache --review /private/review.json --answers /private/answers.json --output /private/draft.pdf
```

Do not treat an unreviewed field map as complete. Resolve duplicate detections, table cells, formatted masks, repeated incidents, conditional choices and manual sections before certifying a form. Never guess allegations, legal relief, signatures, court identifiers or attorney information. Use confirmed facts, honor address confidentiality and seek appropriate legal review. No private petition or answers are included.
