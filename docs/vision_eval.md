# Phase 0 Vision Evaluation & Domain-Shift Report (GATE 1)

**Date:** 2026-12-01  
**Branch:** `vision/phase0-eval-spike`  
**Benchmark Script:** `vision/evaluate_baseline.py` (reproducible from one command: `.venv/bin/python vision/evaluate_baseline.py`)  
**Dataset:** Chuquimarca et al. Real Cavendish Banana Dataset (`CC BY 4.0`, `3,495` real images across 4 classes: `UNDER_RIPE`, `HALF_RIPE`, `RIPE`, `OVER_RIPE`).  
**Environment:** `scikit-learn==1.8.0`, `joblib==1.6.0`, `scipy==1.18.1` (matching the `scikit-learn 1.8.0` version stored inside the friend's reference `baseline_color_rf.joblib`).

---

## 1. Split-Protocol Audit (Why 77.7% Must Be Audited Before Quoting)

An audit of the 3,495 images in `Chuquimarca et al. Real Dataset` revealed:
1. **No explicit fruit-ID folders:** Images are stored flat by split and class (`train/`, `validation/`, `test/` × `Class A..D`), with numeric filenames including multi-shot/copy suffixes (e.g., `100.png`, `100 (2).png`, `414 (2).png`, `414 - copia.png`).
2. **Exact duplicate and stem-ID collisions:**
   - **12 exact MD5 duplicate files** exist across the dataset (reducing `3,495` files to `3,483` unique MD5 images), including `3` exact MD5 duplicates spanning Chuquimarca's original `train` and `test` folders (`2` across `train` and `validation`).
   - Grouping by connected components of `(class, normalized_stem)` and `MD5` produces **`2,845` unique groups** out of `3,495` images.
3. **Friend's split protocol (`700 / 152 / 148`, `seed=42`):**
   - Friend's `evaluate_baseline.py` pooled `train + validation + test`, subsampled `250` images per class (`1,000` total), and split **by image filename** (`70% / 15% / 15%`).
   - Reproducing that exact split yields **`10` stem/group overlaps between train and test** and **`9` between train and validation** (0 exact MD5 overlaps inside the 1,000-sample subset).
   - Both the friend's reference artifact (`baseline_color_rf.joblib`) and our local retrain on that exact split achieve **`0.7770` accuracy (`0.7767` macro-F1)** on those `148` test images.

### Split Comparison Summary (Chuquimarca Real Cavendish Dataset)

| Protocol | Split Sizes (Train / Val / Test) | Stem/MD5 Group Overlap (Train∩Test) | RF (100 trees, depth=8) Test Acc | RF (100, depth=8) Macro-F1 |
|---|---:|---:|---:|---:|
| Friend's pooled image-random (`1,000` imgs, `seed=42`) | `700 / 152 / 148` | `10` | `0.7770` | `0.7767` |
| Chuquimarca original author split (`3,495` imgs) | `2,096 / 700 / 699` | `56` stems + `3` MD5 | `0.8612` | `0.8373` |
| **Strict Grouped Split** (`3,483` deduped imgs, 5-fold `StratifiedGroupKFold` fold 0=test, fold 1=val) | `2,090 / 696 / 697` | **`0`** | **`0.8608`** | **`0.8392`** |
| **Strict Grouped 5-Fold CV** (`3,483` deduped imgs) | 5 folds (~2,786 / 697) | **`0`** | **`0.8771 ± 0.0078`** | **`0.8572`** |

> **Key takeaway:** Once trained on the larger deduplicated dataset with strict zero-overlap grouping (`2,090` train images instead of `700`), the Random Forest improves to **`0.8608` accuracy (`0.8392` macro-F1)** for `RF(100, depth=8)` and **`0.8867` accuracy (`0.8673` macro-F1)** for `RF(200, depth=12)` on the `697` strictly held-out test images (`0` stem/MD5 overlap). Note that Chuquimarca filenames lack an explicit banana-ID tag, so stem+MD5 grouping eliminates filename/duplicate leakage, though multiple distinct numbers from the same photo session could still share lighting/background cues.

---

## 2. (a) Held-Out Dataset Comparison: RF vs. Existing HSV Heuristic

Evaluated on the strict grouped held-out test set (`n = 697` images, `0` stem/MD5 overlap):

### Validation Model Selection (`n = 696`)
| Model | Val Accuracy | Val Macro-F1 |
|---|---:|---:|
| Dummy Majority | `0.4080` | `0.1449` |
| Logistic Regression (`StandardScaler`) | `0.7241` | `0.7021` |
| Linear SVM (`StandardScaler`) | `0.7586` | `0.7312` |
| Random Forest (`n=100, max_depth=8`) | `0.8376` | `0.8159` |
| **Random Forest (`n=200, max_depth=12`)** *(local artifact `rf_cavendish_v1.joblib`)* | **`0.8707`** | **`0.8490`** |

### Held-Out Test Comparison (`n = 697`)
| Classifier | Test Accuracy | Test Macro-F1 | 5-Fold Grouped CV Mean Acc |
|---|---:|---:|---:|
| **Local RF (`n=200, depth=12`)** | **`0.8867`** | **`0.8673`** | — |
| **Local RF (`n=100, depth=8`)** | **`0.8608`** | **`0.8392`** | **`0.8771 ± 0.0078`** |
| HSV Heuristic (calibrated cutoffs `[3.4, 4.6, 6.2]` on val) | `0.6083` | `0.5194` | `0.6015` |
| HSV Heuristic (natural rubric cutoffs `[2.5, 4.2, 5.5]`) | `0.4548` | `0.4093` | — |

Confusion matrix for `RF(200, depth=12)` vs `HSV (calibrated)` on the `697` held-out test images (`[UNDER_RIPE, HALF_RIPE, RIPE, OVER_RIPE]`):
- **RF:** `[[271, 14, 0, 0], [16, 139, 6, 2], [0, 16, 84, 11], [0, 1, 13, 124]]`
- **HSV (calibrated):** `[[243, 37, 5, 0], [69, 31, 39, 24], [0, 1, 38, 72], [2, 3, 21, 112]]`

HSV struggles heavily to separate `HALF_RIPE` (recall `31/163 = 19%`) and `RIPE` vs `OVER_RIPE` (`72/111` `RIPE` images misclassified as `OVER_RIPE`).

---

## 3. (b) Pipeline Domain-Shift & Foreground Masking Check

### 3.1 Real Cavendish Test Images Routed Through `MultiBatchCropper` + `LightingNormalizer`

We tested `120` balanced held-out test images (`30`/class) placed into `1200×800` wide-angle tray composites (`B1`, `B2`, `B3` + `REF` 18% gray card), cropped by `vision/cropper.py`, and white-balanced by `vision/normalizer.py`.

#### Case A: Full-ROI Banana Crops (banana fills ROI, minimal exposed tray)
| Scenario | RF Acc | RF F1 | HSV Acc | HSV F1 | Mean `fg_fraction` |
|---|---:|---:|---:|---:|---:|
| Neutral white tray | `0.9167` | `0.9165` | `0.5667` | `0.5229` | `0.9857` |
| Neutral wood tray | `0.9167` | `0.9165` | `0.5667` | `0.5229` | `0.9857` |
| Warm incandescent cast (`R*1.25, G*1.02, B*0.72` + gray-card norm) | `0.8083` | `0.8065` | `0.6083` | `0.5716` | `0.9988` |
| Cool fluorescent cast (`R*0.78, G*1.00, B*1.24` + gray-card norm) | `0.8917` | `0.8916` | `0.5750` | `0.5341` | `0.9971` |

#### Case B: Exposed-Tray ROI Crops (banana occupies 65% width × 65% height, exposing 58% tray background)
This tests **specifically** whether the friend's background filter `fg = ~((v > 0.88) & (s < 0.15))` behaves properly on our camera tray crops:

| Exposed Tray Surface | RF Acc | RF F1 | HSV Acc | HSV F1 | Mean `fg_fraction` | Behavior |
|---|---:|---:|---:|---:|---:|---|
| **White tray** (`RGB 242,242,242`) | **`0.9167`** | **`0.9165`** | `0.5667` | `0.5229` | **`0.4165`** | Cleanly masks white tray; RF dominates |
| **Medium gray tray** (`RGB 185,185,185`, `V=0.73`) | `0.5833` | `0.5537` | `0.5667` | `0.5229` | **`0.9940`** | Friend's `V > 0.88` threshold **fails to mask gray tray**, diluting features! |
| **Dark plastic tray** (`RGB 75,78,82`, `V=0.32`) | `0.4500` | `0.3881` | **`0.5667`** | **`0.5229`** | **`0.9940`** | Dark tray passes mask, inflating `dark_spot_ratio`; **RF < HSV**! |
| **Kraft / wood tray** (`RGB 176,146,108`) | `0.3917` | `0.3176` | `0.3667` | `0.3076` | **`0.9940`** | Brown/yellow tray fools both RF and HSV! |

**Critical finding on existing `data/uploads/` crops (`n = 39`):**
- On the `39` existing crop JPEGs in `data/uploads/` (from `tests/test_vision.py`), `mean_fg_fraction` is **`1.0000`** (none of the background pixels were masked out) because `LightingNormalizer` scaled `(240, 240, 240)` white background down to `RGB ~ [208, 219, 209]` (`V ~ 0.858 < 0.88`).

### 3.2 Day-Indexed `data/recorded_run/images/` Frames (Spearman Correlation)

Evaluated across all `41` checkpoints (`Day 0.0` to `Day 5.0`) per batch (`B1`, `B2`, `B3`) in `data/recorded_run/images/`, mapping RF probabilities via expected-value anchors `[1.5, 3.0, 5.0, 6.5]` + `OVER_RIPE` brown-spot nudge:

| Batch | True Stage Range | RF Stage Range | HSV Stage Range | RF Spearman $\rho$ | HSV Spearman $\rho$ | Mean `fg_fraction` |
|---|---|---|---:|---:|---:|---:|
| `B1` (`41` frames) | `2.20 → 7.00` | `1.99 → 6.02` | `1.00 → 6.95` | `0.4902` | `0.5749` | `0.2376` |
| `B2` (`41` frames) | `4.50 → 7.00` | `3.40 → 6.00` | `2.83 → 6.95` | **`-0.7494`** | **`-0.7324`** | `0.2377` |
| `B3` (`41` frames) | `1.50 → 7.00` | `1.91 → 6.11` | `1.00 → 6.95` | `0.7631` | `0.7594` | `0.2377` |

**Why both models got negative Spearman $\rho$ on `B2` (`Stage 4.5 → 7.0`):**
1. The images in `data/recorded_run/images/` are **synthetic cartoon polygons** generated by `simulator/image_replay.py` (flat RGB fills + a constant green stem + a gray card drawn inside the frame).
2. At `Stage 7.0`, `image_replay.py` fills the entire polygon with flat muted brown `RGB (121, 85, 72)`.
   - **HSV heuristic bug:** `green_ratio = 0.01` (from the stem) and `yellow_ratio = 0.00`, so `yellow_fraction = 0 / 0.01 = 0.0`, causing `base_stage = 1.0` + `brown_bonus = 1.8` = **`2.83`** (classifying a completely brown Stage-7 banana as green/turning!).
   - **RF synthetic mismatch:** A flat `RGB (121, 85, 72)` polygon has `V = 0.47 > 0.35`, so `dark_spot_ratio` stays low and `std_h`/`mean_s` do not match real photographic senescent bananas, pulling Stage 7 predictions down to `3.40`.

---

## 4. GATE 1 Recommendation

1. **RF clearly beats HSV on real Cavendish photos** (`88.67%` vs `60.83%` on strictly grouped held-out photos; `80.8%–91.7%` vs `56.7%–60.8%` through `MultiBatchCropper` + `LightingNormalizer` under neutral/warm/cool lighting **when background does not pollute the crop**).
2. **However, the friend's background mask `~((v > 0.88) & (s < 0.15))` has a real domain-shift vulnerability on non-white or dimmed ROI crops:**
   - On a **white tray** (`V > 0.88`), RF gets **`91.67%`** vs HSV `56.67%`.
   - On a **gray or dark plastic tray** (`S < 0.15`, `V <= 0.88`), the mask fails to exclude the tray (`fg_fraction = 0.994`), dropping RF to **`45.0%–58.3%`** (equal to or worse than HSV's `56.7%`, because HSV's `(s > 0.15) & (v > 0.15)` rejects neutral gray/dark backgrounds!).
3. **Recommended path forward for Phase 3 (awaiting your GATE 1 approval):**
   - Proceed with **RF primary + HSV fallback** (`VISION_MODEL=rf|hsv` configurable in config, defaulting to `rf`), **AND**:
     - Use a **white/light-matte tray surface** in the physical rig (matching Chuquimarca's studio distribution), AND/OR
     - Calibrate `LightingNormalizer` (`target_gray_val`) + crop-margin neutral-gray exclusion carefully (or test tightening `s < 0.15` filtering for mid-tone gray backgrounds without stripping dark banana spots) before Phase 3 integration.
   - Also keep `VISION_MODEL=rf|hsv` exposed in config so you can switch back to `hsv` without code changes if real physical camera frames differ.
