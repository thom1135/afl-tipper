"""
Export the trained Random Forest as a compact JSON file for pure-JS inference.
No native modules required — works in Expo Go / standard dev mode.

Usage:
    python export_rf_json.py

Outputs:
    models/randomForrest.json   — bundle into assets/models/ in the Expo app
"""

import json, os, sys
import joblib
import numpy as np

MODEL_PATH  = 'models/randomForrest.pkl'
OUTPUT_PATH = 'models/randomForrest.json'
TRAIN_CSV   = 'data/training/train_2020_2024.csv'

def main():
    model = joblib.load(MODEL_PATH)

    scaler = model.named_steps['standardscaler']
    rf     = model.named_steps['randomforestregressor']

    output = {
        'scaler': {
            'mean':  scaler.mean_.tolist(),
            'scale': scaler.scale_.tolist(),
        },
        'trees': []
    }

    for estimator in rf.estimators_:
        t = estimator.tree_
        output['trees'].append({
            'cl': t.children_left.tolist(),   # children_left
            'cr': t.children_right.tolist(),  # children_right
            'f':  t.feature.tolist(),         # feature index
            'th': t.threshold.tolist(),       # threshold
            'v':  [row[0][0] for row in t.value.tolist()],  # leaf value (flattened)
        })

    with open(OUTPUT_PATH, 'w') as f:
        json.dump(output, f, separators=(',', ':'))

    size_kb = os.path.getsize(OUTPUT_PATH) / 1024
    print(f"Exported {len(output['trees'])} trees -> {OUTPUT_PATH} ({size_kb:.1f} KB)")

    # Verify round-trip accuracy
    import pandas as pd
    train = pd.read_csv(TRAIN_CSV)
    feature_cols = [c for c in train.columns if c not in ('win', 'score')]
    X_sample = train[feature_cols].head(10).values.tolist()

    sklearn_preds = model.predict(train[feature_cols].head(10)).tolist()
    json_preds    = [predict_json(output, row) for row in X_sample]

    max_diff = max(abs(a - b) for a, b in zip(sklearn_preds, json_preds))
    print(f"\nsklearn: {[round(p, 4) for p in sklearn_preds]}")
    print(f"json:    {[round(p, 4) for p in json_preds]}")
    print(f"Max diff: {max_diff:.8f}")
    if max_diff < 1e-6:
        print("\nJSON export verified — predictions match exactly.")
    else:
        print("\nWARNING: predictions differ (floating point rounding expected).")


def predict_tree(tree, features):
    node = 0
    while tree['cl'][node] != -1:
        if features[tree['f'][node]] <= tree['th'][node]:
            node = tree['cl'][node]
        else:
            node = tree['cr'][node]
    return tree['v'][node]


def predict_json(model, raw_features):
    mean  = model['scaler']['mean']
    scale = model['scaler']['scale']
    scaled = [(x - mean[i]) / scale[i] for i, x in enumerate(raw_features)]
    total = sum(predict_tree(t, scaled) for t in model['trees'])
    return total / len(model['trees'])


if __name__ == '__main__':
    main()