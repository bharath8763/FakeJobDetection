import joblib

model = joblib.load("fake_job_model.pkl")

job_post = input("Paste a job post: ")
prediction = model.predict([job_post])[0]

if prediction == 1:
    print("Prediction: Possibly fake ⚠️")
else:
    print("Prediction: Likely real 👌")