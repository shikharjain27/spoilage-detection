"""Phase 0 Computer Vision Benchmark, Split-Protocol Audit & Domain-Shift Evaluation.

Adapted in part from GouravS-07/banana-spoilage-prototype (`vision_evaluation/evaluate_baseline.py`),
used with permission from the repository author (see THIRD_PARTY.md).

Evaluates:
1. Friend's image-level random split (1,000 images) vs. grouped split by (class, stem + MD5 cluster)
   on the Chuquimarca et al. Real Cavendish Banana Dataset (CC BY 4.0, 3,495 images).
2. 5-fold StratifiedGroupKFold cross-validation across all 3,495 images.
3. Side-by-side comparison of Random Forest (12 HSV + dark-spot features) vs. existing
   HSV heuristic (vision/classifier.py) on:
   (a) Held-out Chuquimarca test images (4-class accuracy & macro-F1), and
   (b) Pipeline domain-shift frames (ROI-cropped + gray-card-normalized tray composites
       across lighting shifts, plus day-indexed recorded_run sequences for Spearman rho).
"""

import hashlib
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import sklearn
from PIL import Image, ImageDraw
from scipy.stats import spearmanr
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from vision.classifier import BananaRipenessClassifier
from vision.cropper import MultiBatchCropper
from vision.feature_extractor import FEATURE_NAMES, extract_features_from_image, inspect_foreground_mask
from vision.normalizer import LightingNormalizer

RANDOM_SEED = 42
DATASET_BASE = REPO_ROOT / "data" / "datasets" / "chuquimarca_banana" / "Banana Images" / "Real Dataset"
FRIEND_ARTIFACT_PATH = Path(
    "/home/shikz/.gemini/antigravity/brain/006ac4f1-fe6c-4a2c-87c0-dd9ef7e7f05a/scratch/friend-repo/vision_evaluation/baseline_color_rf.joblib"
)
MODELS_DIR = REPO_ROOT / "vision" / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

CLASS_MAP = {"Class A": 0, "Class B": 1, "Class C": 2, "Class D": 3}
CLASS_NAMES = ["Class A (Unripe)", "Class B (Half-Ripe)", "Class C (Ripe)", "Class D (Overripe)"]
CLASS_CODES = ["UNDER_RIPE", "HALF_RIPE", "RIPE", "OVER_RIPE"]
CLASS_ANCHORS = np.array([1.5, 3.0, 5.0, 6.5], dtype=np.float32)


def _normalized_stem(path_str: str) -> str:
    p = Path(path_str)
    name = p.stem
    name = re.sub(r"\s*\(\d+\)$", "", name)
    name = re.sub(r"\s*-\s*copia$", "", name)
    return f"{p.parent.name}:{name}"


def collect_chuquimarca_records() -> List[Dict[str, Any]]:
    """Load all 3,495 real dataset records with stem + MD5 connected-component group IDs."""
    records: List[Dict[str, Any]] = []
    for orig_split in ["train", "validation", "test"]:
        split_dir = DATASET_BASE / orig_split
        for cls_name, cls_idx in CLASS_MAP.items():
            for p in sorted((split_dir / cls_name).glob("*.png")):
                md5 = hashlib.md5(p.read_bytes()).hexdigest()
                records.append({
                    "path": str(p),
                    "rel_path": str(p.relative_to(DATASET_BASE)),
                    "orig_split": orig_split,
                    "cls_name": cls_name,
                    "label": cls_idx,
                    "stem_key": _normalized_stem(str(p)),
                    "md5": md5,
                })

    # Union-Find to merge any records sharing either stem_key or exact MD5
    parent = list(range(len(records)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    by_stem: Dict[str, int] = {}
    by_md5: Dict[str, int] = {}
    for idx, rec in enumerate(records):
        sk = rec["stem_key"]
        mk = rec["md5"]
        if sk in by_stem:
            union(idx, by_stem[sk])
        else:
            by_stem[sk] = idx
        if mk in by_md5:
            union(idx, by_md5[mk])
        else:
            by_md5[mk] = idx

    for idx, rec in enumerate(records):
        rec["group_id"] = f"grp_{find(idx)}"

    return records


def extract_features_batch(records: List[Dict[str, Any]]) -> np.ndarray:
    return np.array([extract_features_from_image(r["path"]) for r in records], dtype=np.float32)


def reproduce_friend_split(records: List[Dict[str, Any]]) -> Tuple[List[Dict], List[Dict], List[Dict]]:
    """Exact reproduction of friend's build_stratified_split (250/class, 70/15/15 image-random)."""
    by_class = {0: [], 1: [], 2: [], 3: []}
    for r in records:
        by_class[r["label"]].append(r)

    random.seed(RANDOM_SEED)
    train_r, val_r, test_r = [], [], []
    for cls_idx in range(4):
        cls_recs = sorted(by_class[cls_idx], key=lambda x: x["path"])
        random.shuffle(cls_recs)
        cls_recs = cls_recs[:250]
        n = len(cls_recs)
        n_train = int(round(n * 0.70))
        n_val = int(round(n * 0.15))
        train_r.extend(cls_recs[:n_train])
        val_r.extend(cls_recs[n_train:n_train + n_val])
        test_r.extend(cls_recs[n_train + n_val:])
    return train_r, val_r, test_r


def build_grouped_split(
    records: List[Dict[str, Any]],
    deduplicate_md5: bool = True,
    n_splits: int = 5,
) -> Tuple[List[Dict], List[Dict], List[Dict]]:
    """Deterministic grouped stratified split (zero stem or MD5 overlap across splits)."""
    working = records
    if deduplicate_md5:
        seen_md5 = set()
        deduped = []
        for r in records:
            if r["md5"] not in seen_md5:
                seen_md5.add(r["md5"])
                deduped.append(r)
        working = deduped

    y = np.array([r["label"] for r in working])
    groups = np.array([r["group_id"] for r in working])
    sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=RANDOM_SEED)
    folds = list(sgkf.split(np.zeros(len(working)), y, groups))
    # Fold 0 -> test (~20%), Fold 1 -> val (~20%), Folds 2..4 -> train (~60%)
    test_idx = set(folds[0][1].tolist())
    val_idx = set(folds[1][1].tolist())
    train_r, val_r, test_r = [], [], []
    for i, r in enumerate(working):
        if i in test_idx:
            test_r.append(r)
        elif i in val_idx:
            val_r.append(r)
        else:
            train_r.append(r)
    return train_r, val_r, test_r


def hsv_stage_to_4class(stage: float, cutoffs: Tuple[float, float, float] = (2.5, 4.2, 5.5)) -> int:
    c1, c2, c3 = cutoffs
    if stage < c1:
        return 0  # UNDER_RIPE
    if stage < c2:
        return 1  # HALF_RIPE
    if stage < c3:
        return 2  # RIPE
    return 3  # OVER_RIPE


def calibrate_hsv_cutoffs(stages: np.ndarray, y_true: np.ndarray) -> Tuple[float, float, float]:
    """Grid-search monotonic stage cutoffs on validation set for fair HSV comparison."""
    best_f1 = -1.0
    best_cutoffs = (2.5, 4.2, 5.5)
    for c1 in np.arange(1.8, 3.6, 0.2):
        for c2 in np.arange(c1 + 0.4, 5.0, 0.2):
            for c3 in np.arange(c2 + 0.4, 6.2, 0.2):
                preds = np.array([hsv_stage_to_4class(float(s), (c1, c2, c3)) for s in stages])
                f1 = f1_score(y_true, preds, average="macro", zero_division=0)
                if f1 > best_f1:
                    best_f1 = f1
                    best_cutoffs = (round(float(c1), 2), round(float(c2), 2), round(float(c3), 2))
    return best_cutoffs


def rf_probs_to_stage(probs: np.ndarray, brown_spot_ratio: float = 0.0) -> float:
    """Q1 condition 4 continuous stage mapping: expected value over anchors + OVER_RIPE nudge."""
    base_stage = float(np.dot(probs, CLASS_ANCHORS))
    if int(np.argmax(probs)) == 3:
        # Monotonic, bounded nudge into [6.0, 7.0] driven by dark-spot ratio
        nudge = 0.5 * min(1.0, brown_spot_ratio / 0.15)
        base_stage = min(7.0, max(6.0, base_stage + nudge))
    return round(max(1.0, min(7.0, base_stage)), 2)


def make_tray_composite(
    crop_images: List[Image.Image],
    tray_bg_rgb: Tuple[int, int, int] = (176, 146, 108),
    lighting_gains: Tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> Image.Image:
    """Place 3 banana images into MultiBatchCropper ROIs B1/B2/B3 + 18% gray card in REF."""
    w, h = 1200, 800
    canvas = Image.new("RGB", (w, h), color=tray_bg_rgb)
    draw = ImageDraw.Draw(canvas)
    # Subtle wood/tray texture lines
    for y_line in range(0, h, 24):
        line_col = tuple(max(0, min(255, c - 8)) for c in tray_bg_rgb)
        draw.line([(0, y_line), (w, y_line)], fill=line_col, width=2)

    # Paste 3 batch crops inside DEFAULT_ROI_LAYOUT regions
    rois = [
        (int(0.05 * w), int(0.20 * h), int(0.35 * w), int(0.85 * h)),
        (int(0.35 * w), int(0.20 * h), int(0.65 * w), int(0.85 * h)),
        (int(0.65 * w), int(0.20 * h), int(0.95 * w), int(0.85 * h)),
    ]
    for img, (x0, y0, x1, y1) in zip(crop_images, rois):
        resized = img.convert("RGB").resize((x1 - x0, y1 - y0))
        canvas.paste(resized, (x0, y0))

    # 18% gray reference card in REF ROI (0.82, 0.04, 0.96, 0.18)
    rx0, ry0, rx1, ry1 = int(0.82 * w), int(0.04 * h), int(0.96 * w), int(0.18 * h)
    draw.rectangle([(rx0, ry0), (rx1, ry1)], fill=(128, 128, 128))

    # Apply ambient lighting tint across the entire composite (simulating warm/cool lights)
    if lighting_gains != (1.0, 1.0, 1.0):
        arr = np.array(canvas, dtype=np.float32)
        arr[:, :, 0] = np.clip(arr[:, :, 0] * lighting_gains[0], 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * lighting_gains[1], 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * lighting_gains[2], 0, 255)
        canvas = Image.fromarray(arr.astype(np.uint8))

    return canvas


def main() -> None:
    print("Loading Chuquimarca Real Dataset...")
    records = collect_chuquimarca_records()
    print(f"Total dataset images: {len(records)}")

    # Pre-extract features for all 3,495 images once
    print("Extracting 12-dim HSV/spot features for all 3,495 images...")
    X_all = extract_features_batch(records)
    y_all = np.array([r["label"] for r in records])
    groups_all = np.array([r["group_id"] for r in records])
    idx_by_path = {r["path"]: i for i, r in enumerate(records)}

    hsv_clf = BananaRipenessClassifier()
    print("Running existing HSV heuristic on all 3,495 images...")
    hsv_stages_all = np.array(
        [hsv_clf.classify_image(Image.open(r["path"]))["ripeness_stage"] for r in records],
        dtype=np.float32,
    )

    # --- 1. Reproduce Friend's 1,000-image Split & Compare Reference Artifact vs Local Retrain ---
    f_tr, f_va, f_te = reproduce_friend_split(records)
    f_tr_idx = [idx_by_path[r["path"]] for r in f_tr]
    f_va_idx = [idx_by_path[r["path"]] for r in f_va]
    f_te_idx = [idx_by_path[r["path"]] for r in f_te]

    rf_friend_repro = RandomForestClassifier(n_estimators=100, max_depth=8, random_state=RANDOM_SEED)
    rf_friend_repro.fit(X_all[f_tr_idx], y_all[f_tr_idx])
    f_repro_preds = rf_friend_repro.predict(X_all[f_te_idx])

    friend_ref_acc = None
    friend_ref_f1 = None
    if FRIEND_ARTIFACT_PATH.exists():
        ref_bundle = joblib.load(FRIEND_ARTIFACT_PATH)
        ref_preds = ref_bundle["model"].predict(X_all[f_te_idx])
        friend_ref_acc = round(float(accuracy_score(y_all[f_te_idx], ref_preds)), 4)
        friend_ref_f1 = round(float(f1_score(y_all[f_te_idx], ref_preds, average="macro")), 4)

    f_tr_groups = set(r["group_id"] for r in f_tr)
    f_te_groups = set(r["group_id"] for r in f_te)
    f_va_groups = set(r["group_id"] for r in f_va)

    # --- 2. Chuquimarca Original Author Split Audit ---
    orig_tr_idx = [i for i, r in enumerate(records) if r["orig_split"] == "train"]
    orig_va_idx = [i for i, r in enumerate(records) if r["orig_split"] == "validation"]
    orig_te_idx = [i for i, r in enumerate(records) if r["orig_split"] == "test"]
    rf_orig = RandomForestClassifier(n_estimators=100, max_depth=8, random_state=RANDOM_SEED)
    rf_orig.fit(X_all[orig_tr_idx], y_all[orig_tr_idx])
    orig_preds = rf_orig.predict(X_all[orig_te_idx])

    # --- 3. Strict Grouped Stratified Split (Deduplicated + Zero Stem/MD5 Leakage) ---
    g_tr, g_va, g_te = build_grouped_split(records, deduplicate_md5=True, n_splits=5)
    g_tr_idx = [idx_by_path[r["path"]] for r in g_tr]
    g_va_idx = [idx_by_path[r["path"]] for r in g_va]
    g_te_idx = [idx_by_path[r["path"]] for r in g_te]

    candidates = {
        "Dummy Majority": DummyClassifier(strategy="most_frequent"),
        "Logistic Regression": Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=RANDOM_SEED))]),
        "Linear SVM": Pipeline([("scaler", StandardScaler()), ("clf", LinearSVC(dual="auto", random_state=RANDOM_SEED))]),
        "Random Forest (100, depth=8)": RandomForestClassifier(n_estimators=100, max_depth=8, random_state=RANDOM_SEED),
        "Random Forest (200, depth=12)": RandomForestClassifier(n_estimators=200, max_depth=12, random_state=RANDOM_SEED),
    }

    val_summary = {}
    for name, mdl in candidates.items():
        mdl.fit(X_all[g_tr_idx], y_all[g_tr_idx])
        vp = mdl.predict(X_all[g_va_idx])
        val_summary[name] = {
            "val_acc": round(float(accuracy_score(y_all[g_va_idx], vp)), 4),
            "val_macro_f1": round(float(f1_score(y_all[g_va_idx], vp, average="macro")), 4),
            "model": mdl,
        }

    best_name = max(val_summary, key=lambda k: val_summary[k]["val_macro_f1"])
    best_model = val_summary[best_name]["model"]
    # Also evaluate standard RF(100, depth=8) on grouped held-out test for direct comparison
    rf_grouped_100 = val_summary["Random Forest (100, depth=8)"]["model"]

    g_rf_best_preds = best_model.predict(X_all[g_te_idx])
    g_rf_100_preds = rf_grouped_100.predict(X_all[g_te_idx])

    # Calibrate HSV cutoffs on grouped validation set, and also test natural rubric cutoffs
    hsv_natural_preds = np.array([hsv_stage_to_4class(float(s)) for s in hsv_stages_all[g_te_idx]])
    best_hsv_cutoffs = calibrate_hsv_cutoffs(hsv_stages_all[g_va_idx], y_all[g_va_idx])
    hsv_cal_preds = np.array([hsv_stage_to_4class(float(s), best_hsv_cutoffs) for s in hsv_stages_all[g_te_idx]])

    # --- 4. 5-Fold StratifiedGroupKFold Cross-Validation across all deduplicated images ---
    seen_md5 = set()
    dedup_indices = []
    for i, r in enumerate(records):
        if r["md5"] not in seen_md5:
            seen_md5.add(r["md5"])
            dedup_indices.append(i)
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=RANDOM_SEED)
    cv_rf_accs, cv_rf_f1s, cv_hsv_accs, cv_hsv_f1s = [], [], [], []
    for tr_i, te_i in sgkf.split(X_all[dedup_indices], y_all[dedup_indices], groups_all[dedup_indices]):
        tr_abs = [dedup_indices[k] for k in tr_i]
        te_abs = [dedup_indices[k] for k in te_i]
        m = RandomForestClassifier(n_estimators=100, max_depth=8, random_state=RANDOM_SEED)
        m.fit(X_all[tr_abs], y_all[tr_abs])
        p_rf = m.predict(X_all[te_abs])
        p_hsv = np.array([hsv_stage_to_4class(float(s), best_hsv_cutoffs) for s in hsv_stages_all[te_abs]])
        cv_rf_accs.append(accuracy_score(y_all[te_abs], p_rf))
        cv_rf_f1s.append(f1_score(y_all[te_abs], p_rf, average="macro"))
        cv_hsv_accs.append(accuracy_score(y_all[te_abs], p_hsv))
        cv_hsv_f1s.append(f1_score(y_all[te_abs], p_hsv, average="macro"))

    # --- 5. GATE 1 Domain-Shift Check (b1): Real held-out images through MultiBatchCropper + LightingNormalizer ---
    cropper = MultiBatchCropper()
    normalizer = LightingNormalizer()

    # Sample up to 120 balanced images (30/class) from grouped held-out test set
    test_by_cls = defaultdict(list)
    for r in g_te:
        test_by_cls[r["label"]].append(r)
    sample_te = []
    for c in range(4):
        sample_te.extend(test_by_cls[c][:30])
    # Pad to multiple of 3
    while len(sample_te) % 3 != 0:
        sample_te.append(sample_te[-1])

    lighting_scenarios = {
        "tray_wood_neutral": ((176, 146, 108), (1.00, 1.00, 1.00)),
        "tray_wood_warm_lamp": ((176, 146, 108), (1.25, 1.02, 0.72)),
        "tray_wood_cool_fluor": ((176, 146, 108), (0.78, 1.00, 1.24)),
        "tray_white_neutral": ((236, 236, 236), (1.00, 1.00, 1.00)),
    }

    domain_shift_results = {}
    for scen_name, (bg_rgb, gains_in) in lighting_scenarios.items():
        y_true_ds, rf_preds_ds, hsv_preds_ds = [], [], []
        fg_fracs, fg_fallbacks = [], []
        for i in range(0, len(sample_te), 3):
            trio = sample_te[i:i + 3]
            imgs = [Image.open(r["path"]).convert("RGB") for r in trio]
            comp = make_tray_composite(imgs, tray_bg_rgb=bg_rgb, lighting_gains=gains_in)
            crops = cropper.crop_frame(comp)
            norm_gains = normalizer.compute_gains(crops["REF"])
            for b_key, rec in zip(["B1", "B2", "B3"], trio):
                norm_crop = normalizer.normalize(crops[b_key], norm_gains)
                m_stats = inspect_foreground_mask(norm_crop)
                fg_fracs.append(m_stats["fg_fraction"])
                fg_fallbacks.append(m_stats["used_fallback_full_frame"])

                feats = extract_features_from_image(norm_crop).reshape(1, -1)
                rf_preds_ds.append(int(best_model.predict(feats)[0]))
                hsv_res = hsv_clf.classify_image(norm_crop)
                hsv_preds_ds.append(hsv_stage_to_4class(hsv_res["ripeness_stage"], best_hsv_cutoffs))
                y_true_ds.append(rec["label"])

        domain_shift_results[scen_name] = {
            "n_samples": len(y_true_ds),
            "rf_acc": round(float(accuracy_score(y_true_ds, rf_preds_ds)), 4),
            "rf_macro_f1": round(float(f1_score(y_true_ds, rf_preds_ds, average="macro")), 4),
            "hsv_acc": round(float(accuracy_score(y_true_ds, hsv_preds_ds)), 4),
            "hsv_macro_f1": round(float(f1_score(y_true_ds, hsv_preds_ds, average="macro")), 4),
            "mean_fg_fraction": round(float(np.mean(fg_fracs)), 4),
            "min_fg_fraction": round(float(np.min(fg_fracs)), 4),
            "fallback_count": int(sum(fg_fallbacks)),
        }

    # --- 5b. Exposed-tray domain-shift check (banana occupies 65% of ROI crop, exposing tray background) ---
    exposed_tray_scenarios = {
        "white_tray_65pct": (242, 242, 242),
        "gray_tray_65pct": (185, 185, 185),
        "kraft_wood_tray_65pct": (176, 146, 108),
        "dark_plastic_tray_65pct": (75, 78, 82),
    }
    exposed_tray_results = {}
    for scen_name, bg_rgb in exposed_tray_scenarios.items():
        y_t, y_rf, y_hsv, fg_f = [], [], [], []
        for i in range(0, len(sample_te), 3):
            trio = sample_te[i:i + 3]
            w, h = 1200, 800
            comp = Image.new("RGB", (w, h), color=bg_rgb)
            draw = ImageDraw.Draw(comp)
            rois = [
                (int(0.05 * w), int(0.20 * h), int(0.35 * w), int(0.85 * h)),
                (int(0.35 * w), int(0.20 * h), int(0.65 * w), int(0.85 * h)),
                (int(0.65 * w), int(0.20 * h), int(0.95 * w), int(0.85 * h)),
            ]
            for rec, (x0, y0, x1, y1) in zip(trio, rois):
                rw, rh = x1 - x0, y1 - y0
                bw, bh = int(rw * 0.65), int(rh * 0.65)
                ox, oy = x0 + (rw - bw) // 2, y0 + (rh - bh) // 2
                im = Image.open(rec["path"]).convert("RGB").resize((bw, bh))
                comp.paste(im, (ox, oy))
            draw.rectangle([(int(0.82 * w), int(0.04 * h)), (int(0.96 * w), int(0.18 * h))], fill=(128, 128, 128))
            crops = cropper.crop_frame(comp)
            gains = normalizer.compute_gains(crops["REF"])
            for b_key, rec in zip(["B1", "B2", "B3"], trio):
                nc = normalizer.normalize(crops[b_key], gains)
                fg_f.append(inspect_foreground_mask(nc)["fg_fraction"])
                feats = extract_features_from_image(nc).reshape(1, -1)
                y_rf.append(int(best_model.predict(feats)[0]))
                hr = hsv_clf.classify_image(nc)
                y_hsv.append(hsv_stage_to_4class(hr["ripeness_stage"], best_hsv_cutoffs))
                y_t.append(rec["label"])
        exposed_tray_results[scen_name] = {
            "n_samples": len(y_t),
            "rf_acc": round(float(accuracy_score(y_t, y_rf)), 4),
            "rf_macro_f1": round(float(f1_score(y_t, y_rf, average="macro")), 4),
            "hsv_acc": round(float(accuracy_score(y_t, y_hsv)), 4),
            "hsv_macro_f1": round(float(f1_score(y_t, y_hsv, average="macro")), 4),
            "mean_fg_fraction": round(float(np.mean(fg_f)), 4),
        }

    # --- 6. GATE 1 Domain-Shift Check (b2): Day-indexed recorded_run frames (Spearman rho) ---
    meta_path = REPO_ROOT / "data" / "recorded_run" / "run_metadata.json"
    recorded_spearman = {}
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        for batch_id in ["B1", "B2", "B3"]:
            days, true_stages, rf_stages, hsv_stages, fg_fracs = [], [], [], [], []
            for cp in meta["checkpoints"]:
                img_file = REPO_ROOT / "data" / "recorded_run" / "images" / cp["batches"][batch_id]["image_file"]
                if not img_file.exists():
                    continue
                days.append(cp["elapsed_days"])
                true_stages.append(cp["batches"][batch_id]["stage"])
                feats = extract_features_from_image(img_file).reshape(1, -1)
                probs = best_model.predict_proba(feats)[0]
                hsv_res = hsv_clf.classify_image(Image.open(img_file))
                rf_stages.append(rf_probs_to_stage(probs, hsv_res["brown_spot_ratio"]))
                hsv_stages.append(hsv_res["ripeness_stage"])
                fg_fracs.append(inspect_foreground_mask(img_file)["fg_fraction"])

            rho_rf, p_rf = spearmanr(days, rf_stages)
            rho_hsv, p_hsv = spearmanr(days, hsv_stages)
            recorded_spearman[batch_id] = {
                "n_frames": len(days),
                "true_stage_range": [min(true_stages), max(true_stages)],
                "rf_stage_range": [min(rf_stages), max(rf_stages)],
                "hsv_stage_range": [min(hsv_stages), max(hsv_stages)],
                "rf_spearman_rho": round(float(rho_rf), 4) if not np.isnan(rho_rf) else None,
                "hsv_spearman_rho": round(float(rho_hsv), 4) if not np.isnan(rho_hsv) else None,
                "mean_fg_fraction": round(float(np.mean(fg_fracs)), 4),
            }

    # --- 7. Check existing data/uploads/ cropped frames ---
    uploads_dir = REPO_ROOT / "data" / "uploads"
    uploads_stats = {"count": 0, "mean_fg_fraction": None, "min_fg_fraction": None, "fallback_count": 0}
    if uploads_dir.exists():
        crop_files = sorted([p for p in uploads_dir.glob("*.jpg") if not p.name.startswith("composite_")])
        if crop_files:
            u_fracs, u_fb = [], []
            for cf in crop_files:
                ms = inspect_foreground_mask(cf)
                u_fracs.append(ms["fg_fraction"])
                u_fb.append(ms["used_fallback_full_frame"])
            uploads_stats = {
                "count": len(crop_files),
                "mean_fg_fraction": round(float(np.mean(u_fracs)), 4),
                "min_fg_fraction": round(float(np.min(u_fracs)), 4),
                "fallback_count": int(sum(u_fb)),
            }

    # --- 8. Save Local Retrained Model & Split Manifest ---
    artifact_out = MODELS_DIR / "rf_cavendish_v1.joblib"
    joblib.dump(
        {
            "model": best_model,
            "model_architecture": best_name,
            "model_version": "color-rf-cavendish-v1",
            "feature_names": FEATURE_NAMES,
            "class_codes": CLASS_CODES,
            "class_names": CLASS_NAMES,
            "class_anchors": CLASS_ANCHORS.tolist(),
            "random_seed": RANDOM_SEED,
            "sklearn_version": sklearn.__version__,
            "joblib_version": joblib.__version__,
            "dataset": "Chuquimarca et al. Real Cavendish Dataset (CC BY 4.0)",
            "split_protocol": "5-fold StratifiedGroupKFold (grouped by normalized stem + MD5, MD5-deduplicated)",
        },
        artifact_out,
    )

    manifest_out = MODELS_DIR / "split_manifest.json"
    manifest_out.write_text(
        json.dumps(
            {
                "dataset": "Chuquimarca et al. Real Cavendish Dataset (CC BY 4.0)",
                "random_seed": RANDOM_SEED,
                "split_protocol": "grouped_by_stem_and_md5_deduplicated",
                "train_rel_paths": [r["rel_path"] for r in g_tr],
                "val_rel_paths": [r["rel_path"] for r in g_va],
                "held_out_test_rel_paths": [r["rel_path"] for r in g_te],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    summary = {
        "environment": {
            "sklearn_version": sklearn.__version__,
            "joblib_version": joblib.__version__,
            "dataset_total_images": len(records),
            "deduplicated_images": len(dedup_indices),
            "unique_groups": len(set(groups_all)),
        },
        "friend_split_reproduction": {
            "split_counts": {"train": len(f_tr), "val": len(f_va), "test": len(f_te)},
            "stem_or_md5_group_overlap_train_test": len(f_tr_groups & f_te_groups),
            "stem_or_md5_group_overlap_train_val": len(f_tr_groups & f_va_groups),
            "friend_reference_artifact_acc": friend_ref_acc,
            "friend_reference_artifact_macro_f1": friend_ref_f1,
            "local_retrain_rf100_acc": round(float(accuracy_score(y_all[f_te_idx], f_repro_preds)), 4),
            "local_retrain_rf100_macro_f1": round(float(f1_score(y_all[f_te_idx], f_repro_preds, average="macro")), 4),
        },
        "original_chuquimarca_split": {
            "split_counts": {"train": len(orig_tr_idx), "val": len(orig_va_idx), "test": len(orig_te_idx)},
            "rf100_acc": round(float(accuracy_score(y_all[orig_te_idx], orig_preds)), 4),
            "rf100_macro_f1": round(float(f1_score(y_all[orig_te_idx], orig_preds, average="macro")), 4),
        },
        "grouped_split_evaluation": {
            "split_counts": {"train": len(g_tr), "val": len(g_va), "test": len(g_te)},
            "train_test_group_overlap": len(set(r["group_id"] for r in g_tr) & set(r["group_id"] for r in g_te)),
            "validation_candidates": {
                k: {"val_acc": v["val_acc"], "val_macro_f1": v["val_macro_f1"]}
                for k, v in val_summary.items()
            },
            "selected_model": best_name,
            "held_out_test_selected_rf_acc": round(float(accuracy_score(y_all[g_te_idx], g_rf_best_preds)), 4),
            "held_out_test_selected_rf_macro_f1": round(float(f1_score(y_all[g_te_idx], g_rf_best_preds, average="macro")), 4),
            "held_out_test_rf100_acc": round(float(accuracy_score(y_all[g_te_idx], g_rf_100_preds)), 4),
            "held_out_test_rf100_macro_f1": round(float(f1_score(y_all[g_te_idx], g_rf_100_preds, average="macro")), 4),
            "held_out_test_rf_confusion_matrix": confusion_matrix(y_all[g_te_idx], g_rf_best_preds).tolist(),
            "hsv_natural_cutoffs": [2.5, 4.2, 5.5],
            "held_out_test_hsv_natural_acc": round(float(accuracy_score(y_all[g_te_idx], hsv_natural_preds)), 4),
            "held_out_test_hsv_natural_macro_f1": round(float(f1_score(y_all[g_te_idx], hsv_natural_preds, average="macro")), 4),
            "hsv_calibrated_cutoffs": list(best_hsv_cutoffs),
            "held_out_test_hsv_calibrated_acc": round(float(accuracy_score(y_all[g_te_idx], hsv_cal_preds)), 4),
            "held_out_test_hsv_calibrated_macro_f1": round(float(f1_score(y_all[g_te_idx], hsv_cal_preds, average="macro")), 4),
            "held_out_test_hsv_confusion_matrix": confusion_matrix(y_all[g_te_idx], hsv_cal_preds).tolist(),
        },
        "grouped_5fold_cv": {
            "rf100_mean_acc": round(float(np.mean(cv_rf_accs)), 4),
            "rf100_std_acc": round(float(np.std(cv_rf_accs)), 4),
            "rf100_mean_macro_f1": round(float(np.mean(cv_rf_f1s)), 4),
            "hsv_cal_mean_acc": round(float(np.mean(cv_hsv_accs)), 4),
            "hsv_cal_mean_macro_f1": round(float(np.mean(cv_hsv_f1s)), 4),
        },
        "domain_shift_pipeline_crops": domain_shift_results,
        "domain_shift_exposed_tray_65pct": exposed_tray_results,
        "recorded_run_spearman": recorded_spearman,
        "existing_uploads_fg_mask": uploads_stats,
    }

    summary_path = MODELS_DIR / "evaluation_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"\nSaved artifact to {artifact_out}")
    print(f"Saved split manifest to {manifest_out}")
    print(f"Saved evaluation summary to {summary_path}")


if __name__ == "__main__":
    main()
