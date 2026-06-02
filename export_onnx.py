"""
Export the trained scikit-learn pipeline to ONNX format for use in the React Native app.

Requirements (install once):
    pip install skl2onnx onnxruntime

Usage:
    python export_onnx.py

Outputs:
    models/randomForrest.onnx   — model for bundling in the app
    models/feature_meta.json    — feature names in the correct order
"""

import json
import sys

import joblib
import numpy as np
import pandas as pd

try:
    from skl2onnx import convert_sklearn
    from skl2onnx.common.data_types import FloatTensorType
except ImportError:
    sys.exit("Missing dependency: pip install skl2onnx")

try:
    import onnxruntime as rt
except ImportError:
    sys.exit("Missing dependency: pip install onnxruntime")


FEATURE_COLS = [
    "home_team",
    "away_team",
    "venue",
    "ladder_current",
    "ladder_previous",
    "elo",
    "distance",
    "player_rating",
    "rolling_wins",
    "rolling_percentage",
    "top_10",
]

MODEL_PATH = "models/randomForrest.pkl"
ONNX_PATH = "models/randomForrest.onnx"
META_PATH = "models/feature_meta.json"
TRAIN_CSV = "data/training/train_2020_2024.csv"


def main():
    # --- Load model ---
    print(f"Loading model from {MODEL_PATH}...")
    model = joblib.load(MODEL_PATH)

    # --- Verify feature columns match training data ---
    train_df = pd.read_csv(TRAIN_CSV)
    csv_features = [c for c in train_df.columns if c not in ("win", "score")]
    if csv_features != FEATURE_COLS:
        print(f"WARNING: feature order mismatch")
        print(f"  CSV:    {csv_features}")
        print(f"  Script: {FEATURE_COLS}")
        print("Using CSV column order instead.")
        feature_cols = csv_features
    else:
        feature_cols = FEATURE_COLS

    print(f"Features ({len(feature_cols)}): {feature_cols}")

    # --- Convert to ONNX ---
    print("\nConverting to ONNX...")
    initial_type = [("float_input", FloatTensorType([None, len(feature_cols)]))]
    onnx_model = convert_sklearn(model, initial_types=initial_type, target_opset=17)

    with open(ONNX_PATH, "wb") as f:
        f.write(onnx_model.SerializeToString())
    print(f"Saved: {ONNX_PATH}")

    # --- Save feature metadata ---
    meta = {"features": feature_cols, "n_features": len(feature_cols)}
    with open(META_PATH, "w") as f:
        json.dump(meta, f, indent=2)
    print(f"Saved: {META_PATH}")

    # --- Verify round-trip ---
    print("\nVerifying ONNX round-trip...")
    sess = rt.InferenceSession(ONNX_PATH)
    input_name = sess.get_inputs()[0].name
    output_name = sess.get_outputs()[0].name

    X_sample = train_df[feature_cols].head(10).values.astype(np.float32)
    sklearn_preds = model.predict(X_sample)
    onnx_preds = sess.run([output_name], {input_name: X_sample})[0].flatten()

    max_diff = np.max(np.abs(sklearn_preds - onnx_preds))
    print(f"sklearn: {np.round(sklearn_preds, 4)}")
    print(f"onnx:    {np.round(onnx_preds, 4)}")
    print(f"Max diff: {max_diff:.8f}")

    if max_diff < 1e-4:
        print("\nONNX export verified successfully.")
    else:
        print(f"\nWARNING: predictions differ by {max_diff:.6f} — check ONNX conversion.")


if __name__ == "__main__":
    main()