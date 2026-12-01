import subprocess
import sys
from pathlib import Path

from google.cloud import pubsub_v1
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from check_email import get_gmail_credentials

FOLDER = Path(__file__).resolve().parent
PROJECT = "fakejobdetection8763"
TOPIC = f"projects/{PROJECT}/topics/job-alerts"
SUBSCRIPTION = f"projects/{PROJECT}/subscriptions/job-alerts-local"
PUBSUB_SCOPES = ["https://www.googleapis.com/auth/pubsub"]
PUBSUB_TOKEN = FOLDER / "pubsub_token.json"


def get_pubsub_credentials():
    if PUBSUB_TOKEN.exists():
        return Credentials.from_authorized_user_file(
            str(PUBSUB_TOKEN), PUBSUB_SCOPES
        )

    flow = InstalledAppFlow.from_client_secrets_file(
        str(FOLDER / "credentials.json"), PUBSUB_SCOPES
    )
    credentials = flow.run_local_server(port=0)
    PUBSUB_TOKEN.write_text(credentials.to_json(), encoding="utf-8")
    return credentials


def on_notification(notification):
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(FOLDER / "check_email.py")],
        cwd=FOLDER,
        timeout=120,
    )

    if result.returncode == 0:
        notification.ack()
    else:
        notification.nack()


def main():
    gmail = build("gmail", "v1", credentials=get_gmail_credentials())
    labels = gmail.users().labels().list(userId="me").execute().get("labels", [])

    label_id = next(
        (label["id"] for label in labels if label["name"] == "JobCheck"),
        None,
    )
    if label_id is None:
        raise SystemExit("Gmail label 'JobCheck' was not found.")

    def renew_watch():
        gmail.users().watch(
            userId="me",
            body={
                "topicName": TOPIC,
                "labelIds": [label_id],
                "labelFilterBehavior": "include",
            },
        ).execute()

    with pubsub_v1.SubscriberClient(
        credentials=get_pubsub_credentials()
    ) as subscriber:
        renew_watch()
        listener = subscriber.subscribe(
            SUBSCRIPTION,
            callback=on_notification,
            flow_control=pubsub_v1.types.FlowControl(max_messages=1),
        )

        print("Waiting for JobCheck Gmail notifications...", flush=True)

        try:
            while True:
                try:
                    listener.result(timeout=86400)
                    break
                except TimeoutError:
                    renew_watch()
        except KeyboardInterrupt:
            pass
        finally:
            listener.cancel()


if __name__ == "__main__":
    main()