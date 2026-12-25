# Preserved failed export attempt 001

The first full 1,100-session simulator execution completed all sessions and wrote the raw JSON result. CSV export then failed with `KeyError: 'truth'` because the serializer's column list did not match the session field name `ground_truth`. The CSV file contains only its header and is not a usable result table. This output is retained unchanged for auditability; it is superseded by the successful export after correcting the column mapping. No detector thresholds or scenario definitions were changed.
