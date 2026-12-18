# Local annotation adapter

Render original pages to private pages/page-N.png files, configure a local Label Studio instance with local file serving restricted to that directory, and import export_tasks(data). Export annotations and pass to import_discoveries(data,tasks). Newly discovered fields are added, never automatically approved. Existing predictions are not removed or moved by this adapter. Regenerate semantic review after inventory changes. No hosted annotation service should receive private PDFs.
