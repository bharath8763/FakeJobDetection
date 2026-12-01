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

from dashboard import get_saved_ids, init_database, save_result

FOLDER = Path(__file__).resolve().parent
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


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
        if tag in self.ignored_tags and self.ignored_depth:
            self.ignored_depth -= 1

    def handle_data(self, data):
        if not self.ignored_depth and data.strip():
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


def get_gmail_credentials():
    token_file = FOLDER / "token.json"
    credentials = None

    if token_file.exists():
        credentials = Credentials.from_authorized_user_file(str(token_file), SCOPES)

    if credentials and credentials.valid:
        return credentials

    if credentials and credentials.refresh_token:
        credentials.refresh(Request())
    else:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(FOLDER / "credentials.json"), SCOPES
        )
        credentials = flow.run_local_server(port=0)

    token_file.write_text(credentials.to_json(), encoding="utf-8")
    return credentials


def main():
    init_database()
    saved_ids = get_saved_ids()

    gmail = build("gmail", "v1", credentials=get_gmail_credentials())
    messages = gmail.users().messages()
    model = joblib.load(FOLDER / "fake_job_model.pkl")

    page_token = None
    saved_count = 0

    while True:
        result = messages.list(
            userId="me", q="label:JobCheck", pageToken=page_token
        ).execute()

        for item in result.get("messages", []):
            message_id = item["id"]
            if message_id in saved_ids:
                continue

            message = messages.get(
                userId="me", id=message_id, format="raw"
            ).execute()
            encoded = message["raw"]
            raw = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
            email = BytesParser(policy=policy.default).parsebytes(raw)

            subject = str(email.get("Subject", "(No subject)"))
            text = get_email_text(email)

            if text:
                prediction = model.predict([f"{subject} {text}"])[0]
                verdict = "Possibly fake" if prediction == 1 else "Likely real"
            else:
                verdict = "Skipped: no readable text"

            if save_result(message_id, subject, verdict):
                saved_count += 1
                print(f"{subject} | {verdict}")

            saved_ids.add(message_id)

        page_token = result.get("nextPageToken")
        if not page_token:
            break

    print(f"New email results saved to SQLite: {saved_count}")


if __name__ == "__main__":
    main()