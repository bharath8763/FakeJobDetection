import base64
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path

import joblib
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


class EmailTextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.ignored_tags = {"head", "script", "style"}
        self.ignored_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.ignored_tags:
            self.ignored_depth += 1

    def handle_endtag(self, tag):
        if tag in self.ignored_tags and self.ignored_depth > 0:
            self.ignored_depth -= 1

    def handle_data(self, data):
        if self.ignored_depth == 0 and data.strip():
            self.parts.append(data.strip())


def get_email_text(email):
    plain_body = email.get_body(preferencelist=("plain",))
    if plain_body is not None:
        text = plain_body.get_content().strip()
        if text:
            return text

    html_body = email.get_body(preferencelist=("html",))
    if html_body is None:
        return ""

    parser = EmailTextParser()
    parser.feed(html_body.get_content())
    parser.close()
    return " ".join(parser.parts)


folder = Path(__file__).resolve().parent
scopes = ["https://www.googleapis.com/auth/gmail.readonly"]
token_file = folder / "token.json"

credentials = None
if token_file.exists():
    credentials = Credentials.from_authorized_user_file(str(token_file), scopes)

if not credentials or not credentials.valid:
    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
    else:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(folder / "credentials.json"), scopes
        )
        credentials = flow.run_local_server(port=0)

    token_file.write_text(credentials.to_json(), encoding="utf-8")

model = joblib.load(folder / "fake_job_model.pkl")
gmail = build("gmail", "v1", credentials=credentials)
messages = gmail.users().messages()

result = messages.list(userId="me", q="label:JobCheck", maxResults=5).execute()
job_emails = result.get("messages", [])

if not job_emails:
    print("No emails found. Add the JobCheck label to a job email in Gmail.")

for item in job_emails:
    message = messages.get(userId="me", id=item["id"], format="raw").execute()
    encoded = message["raw"]
    padding = "=" * (-len(encoded) % 4)
    raw = base64.urlsafe_b64decode(encoded + padding)
    email = BytesParser(policy=policy.default).parsebytes(raw)

    subject = str(email.get("Subject", "(No subject)"))
    text = get_email_text(email)

    if not text:
        print(f"{subject} | Skipped: no readable text")
        continue

    prediction = model.predict([subject + " " + text])[0]
    verdict = "Possibly fake" if prediction == 1 else "Likely real"
    print(f"{subject} | {verdict}")