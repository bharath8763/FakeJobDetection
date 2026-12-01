import joblib
import csv


from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

columns = ["title", "company_profile", "description", "requirements", "benefits"]

x = []
y = []

with open("fake_job_postings.csv", encoding="utf-8-sig", newline="") as file:
    for row in csv.DictReader(file):
        x.append(" ".join(row[column] or "" for column in columns))
        y.append(int(row["fraudulent"]))

x_train, x_test, y_train, y_test = train_test_split(
    x, y, test_size=0.2, random_state=42, stratify=y
)

model = make_pipeline(
    TfidfVectorizer(max_features=30000, ngram_range=(1, 2)),
    LogisticRegression(max_iter=1000, class_weight="balanced")
)

print("Training started...")
model.fit(x_train, y_train)

predictions = model.predict(x_test)
print(classification_report(
    y_test, predictions, target_names=["Real job", "Fake job"], zero_division=0
))

joblib.dump(model, "fake_job_model.pkl")
print("Model saved as fake_job_model.pkl")