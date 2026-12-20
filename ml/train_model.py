import csv
import json
import random
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
FEATURES = [
    "study_hours",
    "attendance",
    "previous_score",
    "assignments_completed",
    "sleep_hours",
]


def solve_linear_system(matrix, vector):
    """Solve A * x = b using Gaussian elimination."""
    n = len(vector)
    aug = [row[:] + [vector[i]] for i, row in enumerate(matrix)]

    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[pivot_row] = aug[pivot_row], aug[col]

        pivot = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= pivot

        for row in range(n):
            if row != col:
                factor = aug[row][col]
                for j in range(col, n + 1):
                    aug[row][j] -= factor * aug[col][j]

    return [aug[i][n] for i in range(n)]


def fit_linear_regression(X_rows, y_vals):
    """Train Multiple Linear Regression via Normal Equation: (X^T X)w = X^T y."""
    X_bias = [[1.0] + row for row in X_rows]
    cols = len(X_bias[0])

    xtx = [
        [sum(row[i] * row[j] for row in X_bias) for j in range(cols)]
        for i in range(cols)
    ]
    xty = [sum(row[i] * y for row, y in zip(X_bias, y_vals)) for i in range(cols)]

    params = solve_linear_system(xtx, xty)
    return params[0], params[1:]  # intercept, weights


def predict_score(row, intercept, weights):
    raw = intercept + sum(w * x for w, x in zip(weights, row))
    return max(0.0, min(100.0, raw))


def r2_score(y_true, y_pred):
    mean_y = sum(y_true) / len(y_true)
    ss_res = sum((yt - yp) ** 2 for yt, yp in zip(y_true, y_pred))
    ss_tot = sum((yt - mean_y) ** 2 for yt in y_true)
    return 1 - (ss_res / ss_tot)


# 1. Generate realistic student dataset (100 students) and save as CSV
rng = random.Random(42)
rows = []
for _ in range(100):
    study_hours = round(rng.uniform(1.0, 10.0), 1)
    attendance = round(rng.uniform(55.0, 100.0), 1)
    previous_score = round(rng.uniform(40.0, 98.0), 1)
    assignments_completed = rng.randint(3, 10)
    sleep_hours = round(rng.uniform(4.5, 9.0), 1)

    final_score = (
        0.45 * previous_score
        + 2.8 * study_hours
        + 0.25 * attendance
        + 1.2 * assignments_completed
        + 0.8 * sleep_hours
        - 15.0
        + rng.gauss(0, 2.5)
    )
    final_score = round(max(0.0, min(100.0, final_score)), 1)

    rows.append({
        "study_hours": study_hours,
        "attendance": attendance,
        "previous_score": previous_score,
        "assignments_completed": assignments_completed,
        "sleep_hours": sleep_hours,
        "final_score": final_score,
    })

csv_path = BASE_DIR / "student_data.csv"
with open(csv_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=FEATURES + ["final_score"])
    writer.writeheader()
    writer.writerows(rows)

# 2. Split 80% train / 20% test
split = int(len(rows) * 0.8)
train_rows, test_rows = rows[:split], rows[split:]

X_train = [[r[f] for f in FEATURES] for r in train_rows]
y_train = [r["final_score"] for r in train_rows]
X_test = [[r[f] for f in FEATURES] for r in test_rows]
y_test = [r["final_score"] for r in test_rows]

# 3. Train and evaluate
intercept, weights = fit_linear_regression(X_train, y_train)
preds = [predict_score(x, intercept, weights) for x in X_test]
accuracy = r2_score(y_test, preds)
print(f"Model trained! R² accuracy score: {accuracy:.2%}")

# 4. Try one sample student prediction
sample = [6.0, 88.0, 78.0, 8, 7.5]
sample_pred = predict_score(sample, intercept, weights)
print(f"Sample student predicted final score: {sample_pred:.1f} / 100")

# 5. Save the trained model as JSON so Django can load it
model_path = BASE_DIR / "student_model.json"
with open(model_path, "w", encoding="utf-8") as f:
    json.dump({"features": FEATURES, "intercept": intercept, "weights": weights}, f, indent=2)
print(f"Saved model to: {model_path}")