File | What it is
candidates.jsonl.gz | The 100,000-candidate pool you'll rank. Gzipped JSONL (~52 MB compressed, ~465 MB uncompressed).
sample_candidates.json | First 50 candidates as pretty-printed JSON. Use this to inspect the schema quickly.
job_description.md | The job description you're ranking candidates against. Read it carefully — including the section at the end specifically for hackathon participants.
submission_spec.md | Read this in full before starting. Submission format, rules, compute constraints, evaluation stages.
submission_metadata_template.yaml | Template for the metadata you'll provide alongside your submission.
candidate_schema.json | JSON Schema describing every field in a candidate record.
redrob_signals_doc.md | Reference for the 23 behavioral signals in each candidate's redrob_signals object. 
sample_submission.csv | A format reference. Not a high-quality ranking — just an example of the CSV structure your submission should match.
validate_submission.py | Format validator. Run this on your submission before uploading.