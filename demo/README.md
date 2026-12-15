# Demonstration data

Everything here is synthetic. Harrowden Retail Group, Northbridge Analytics, Calderbrook Systems, Fenwick Digital and Ostara Cloud Services are fictional, and every document carries a "synthetic demonstration document" banner.

- `suppliers/`: the five supplier documents and `manifest.json` (which supplier sent which file). The API loads these exactly as it would an upload. Regenerate with `python demo/generate.py`.
- `scenarios/`: presenter scripts with the values to try and what to expect. The application does not read them; results are always computed live.
