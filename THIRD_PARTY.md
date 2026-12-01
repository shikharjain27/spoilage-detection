# Third-Party Attributions

This project incorporates algorithms, evaluation harnesses, and design patterns adapted from the following sources, used with permission:

## 1. `GouravS-07/banana-spoilage-prototype`
- **Source Repository:** https://github.com/GouravS-07/banana-spoilage-prototype
- **Permission:** Collaborator access and permission granted directly by the repository author.
- **Adapted Components:**
  - 12-dimensional HSV & dark-spot feature extractor (`extract_features_from_image`) and baseline evaluation pipeline (`evaluate_baseline.py`, Random Forest color-feature classifier architecture).
  - Resilient missing-signal weight renormalization, staleness detection, chilling-injury stress concepts, relative gas resistance baseline tracking concepts, server-side provenance safeguards, and chunked RFC 4180 CSV telemetry export patterns.

## 2. Chuquimarca et al. — Banana Ripeness Images Dataset
- **Authors:** Luis Enrique Chuquimarca Jimenez, Boris Vintimilla, Sergio Velastin (ESPOL / VISIGRAPP 2023)
- **Source:** https://github.com/luischuquim/BananaRipeness / Mendeley Data DOI `10.17632/66kjghpjgy.1`
- **License:** Creative Commons Attribution 4.0 International (**CC BY 4.0**)
- **Usage:** Used strictly for training, grouped-split validation, and held-out benchmarking of the banana ripeness classifier.
