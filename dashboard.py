import json
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATABASE = Path(__file__).resolve().with_name("email_results.db")
LOCAL_ORIGINS = {"http://127.0.0.1:8000", "http://localhost:8000"}


def init_database():
    with closing(sqlite3.connect(DATABASE)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS job_emails (
                gmail_id TEXT PRIMARY KEY NOT NULL,
                subject TEXT NOT NULL,
                verdict TEXT NOT NULL,
                checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                removed_at TEXT
            )
        """)
        columns = {row[1] for row in db.execute("PRAGMA table_info(job_emails)")}
        if "removed_at" not in columns:
            db.execute("ALTER TABLE job_emails ADD COLUMN removed_at TEXT")


def get_saved_ids():
    with closing(sqlite3.connect(DATABASE)) as db:
        return {row[0] for row in db.execute("SELECT gmail_id FROM job_emails")}


def save_result(gmail_id, subject, verdict):
    with closing(sqlite3.connect(DATABASE)) as db, db:
        row = db.execute("""
            INSERT INTO job_emails (gmail_id, subject, verdict)
            VALUES (?, ?, ?)
            ON CONFLICT(gmail_id) DO NOTHING
        """, (gmail_id, subject, verdict))
        return row.rowcount == 1


def read_results():
    with closing(sqlite3.connect(DATABASE)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT gmail_id, subject, verdict,
                   replace(checked_at, ' ', 'T') || 'Z' AS time
            FROM job_emails
            WHERE removed_at IS NULL
            ORDER BY checked_at DESC, rowid DESC
        """)
        return [dict(row) for row in rows]


def remove_result(gmail_id):
    with closing(sqlite3.connect(DATABASE)) as db, db:
        row = db.execute("""
            UPDATE job_emails
            SET removed_at = CURRENT_TIMESTAMP
            WHERE gmail_id = ? AND removed_at IS NULL
        """, (gmail_id,))
        return row.rowcount == 1


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fake Job Detection</title>
<style>
    :root {
        color-scheme: dark;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
        background: #08060c;
        color: #fbfaff;
    }
    * { box-sizing: border-box; }
    body { margin: 0; min-height: 100vh; }
    .fluid-background {
        position: fixed;
        inset: 0;
        overflow: hidden;
        pointer-events: none;
        isolation: isolate;
        background: linear-gradient(150deg, #14091f 0%, #08060d 53%, #050507 100%);
    }
    .fluid-background::after {
        content: "";
        position: absolute;
        inset: 0;
        background: linear-gradient(180deg, #09060b00 6%, #09060b22 62%, #09060b80 100%);
    }
    .fluid {
        position: absolute;
        filter: blur(clamp(42px, 7vw, 110px));
        border-radius: 62% 38% 57% 43% / 52% 56% 44% 48%;
        animation: drift 24s ease-in-out infinite alternate;
    }
    .violet {
        width: 76vmax; height: 43vmax; top: -27vmax; left: -17vmax;
        background: radial-gradient(ellipse at 50% 55%, #9a50ff, #5c2299 66%, #5c229900 77%);
        opacity: .54;
    }
    .orchid {
        width: 60vmax; height: 52vmax; top: 2vmax; right: -34vmax;
        background: radial-gradient(ellipse, #7e35d1, #4f1d80 57%, #4f1d8000 75%);
        opacity: .38;
        animation-delay: -7s;
    }
    .amethyst {
        width: 66vmax; height: 46vmax; bottom: -32vmax; left: -18vmax;
        background: radial-gradient(ellipse at 50% 36%, #a260f5, #471965 56%, #47196500 77%);
        opacity: .44;
        animation-delay: -14s;
    }
    .pearl {
        width: 48vmax; height: 45vmax; bottom: -26vmax; right: -2vmax;
        background: radial-gradient(ellipse at 54% 40%, #ede1ff, #8455ae 58%, #8455ae00 78%);
        opacity: .19;
        animation-delay: -18s;
    }
    @keyframes drift {
        from { transform: translate(-3%, -2%) rotate(-12deg) scale(.96); }
        to { transform: translate(12%, 12%) rotate(13deg) scale(1.12); }
    }
    @media (prefers-reduced-motion: reduce) {
        .fluid { animation: none; }
    }
    main {
        position: relative;
        width: min(100% - 36px, 960px);
        margin: 0 auto;
        padding: clamp(44px, 12vh, 116px) 0 48px;
    }
    header { margin-bottom: 32px; }
    h1 {
        font-size: clamp(34px, 6vw, 58px);
        line-height: 1.05;
        letter-spacing: -.055em;
        margin: 0;
        text-shadow: 0 6px 38px #2b0d4199;
    }
    #status { color: #d6ccdf; margin: 13px 0 0; min-height: 1.4em; }
    .glass {
        overflow-x: auto;
        border: 1px solid #dbbbff2b;
        border-radius: 16px;
        background: #15101deb;
        box-shadow: 0 18px 48px #0403078a, inset 0 1px #ffffff0d;
        -webkit-backdrop-filter: blur(7px);
        backdrop-filter: blur(7px);
    }
    table { width: 100%; border-collapse: collapse; }
    th, td { text-align: left; padding: 15px 18px; border-bottom: 1px solid #ffffff12; }
    th {
        color: #e3d9ec;
        font-size: 13px;
        font-weight: 600;
        white-space: nowrap;
        background: #e4caff0d;
    }
    tbody tr:last-child td { border-bottom: 0; }
    tbody tr:hover { background: #d8adff12; }
    td.subject { width: 45%; min-width: 160px; overflow-wrap: anywhere; font-weight: 560; }
    td.when { white-space: nowrap; color: #c2b8cc; font-size: 13px; font-variant-numeric: tabular-nums; }
    td.gmail { white-space: nowrap; color: #a79cb4; }
    td.action, th.action { text-align: right; }
    .gmail-link {
        color: #ead4ff;
        font-size: 12px;
        white-space: nowrap;
        text-decoration: none;
        padding: 5px 9px;
        border: 1px solid #c28bff4d;
        border-radius: 999px;
        background: #ae64ff26;
    }
    .gmail-link:hover { color: white; background: #ae64ff40; text-decoration: underline; }
    .gmail-link:focus-visible { outline: 2px solid #e1baff; outline-offset: 3px; }
    .verdict {
        display: inline-block;
        padding: 5px 10px;
        border: 1px solid #ffffff20;
        border-radius: 999px;
        background: #ffffff09;
        color: #dedee5;
        font-size: 12px;
        white-space: nowrap;
    }
    .flagged { color: #ffadad; background: #441d27; border-color: #9d4854; }
    .likely { color: #a6efbd; background: #173827; border-color: #397a53; }
    button {
        font: inherit;
        font-size: 13px;
        color: #dedee5;
        background: #ffffff09;
        border: 1px solid #ffffff22;
        padding: 7px 12px;
        border-radius: 999px;
        cursor: pointer;
    }
    button:hover { background: #ffffff16; color: white; }
    button.remove-button, #confirm-remove {
        color: #16101d;
        background: #ffffff;
        border-color: #ffffff;
        font-weight: 650;
    }
    button.remove-button:hover, #confirm-remove:hover {
        color: #16101d;
        background: #e9deff;
        border-color: #e9deff;
    }
    button:focus-visible { outline: 2px solid #e1baff; outline-offset: 3px; }
    button:disabled { opacity: .5; cursor: wait; }
    .empty { padding: 36px 18px; color: #aaaab1; text-align: center; }
    dialog {
        max-width: min(420px, 100% - 32px);
        border: 1px solid #ffffff2a;
        border-radius: 22px;
        padding: 24px;
        background: linear-gradient(145deg, #2c1939, #120e19);
        color: inherit;
        box-shadow: 0 24px 90px #000a;
    }
    dialog::backdrop { background: #0009; backdrop-filter: blur(6px); }
    dialog h2 { margin: 0 0 8px; font-size: 21px; letter-spacing: -.025em; }
    dialog p { margin: 0 0 18px; color: #c6c6cb; overflow-wrap: anywhere; }
    .dialog-actions { display: flex; justify-content: flex-end; gap: 8px; }
    @media(max-width: 620px) {
        main { width: calc(100% - 24px); }
        th, td { padding: 12px; }
        td.when { white-space: normal; min-width: 85px; }
    }
</style>
</head>
<body>
<div class="fluid-background" aria-hidden="true">
    <div class="fluid violet"></div>
    <div class="fluid orchid"></div>
    <div class="fluid amethyst"></div>
    <div class="fluid pearl"></div>
</div>
<main>
    <header>
        <h1>Fake Job Detection</h1>
        <p id="status" role="status">Loading email results…</p>
    </header>
    <section class="glass" aria-label="Job email results">
        <table>
            <thead>
                <tr>
                    <th scope="col">Email subject</th>
                    <th scope="col">Prediction</th>
                    <th scope="col">Checked at</th>
                    <th scope="col">Gmail link</th>
                    <th scope="col" class="action">Action</th>
                </tr>
            </thead>
            <tbody id="results"></tbody>
        </table>
        <div id="empty" class="empty" hidden>Waiting for the first saved email result.</div>
    </section>
</main>
<dialog id="remove-dialog" aria-labelledby="remove-title">
    <h2 id="remove-title">Remove this result?</h2>
    <p id="remove-subject"></p>
    <div class="dialog-actions">
        <button type="button" id="cancel-remove">Cancel</button>
        <button type="button" id="confirm-remove">Remove</button>
    </div>
</dialog>
<script>
const body = document.querySelector("#results");
const status = document.querySelector("#status");
const empty = document.querySelector("#empty");
const dialog = document.querySelector("#remove-dialog");
const confirmButton = document.querySelector("#confirm-remove");
let selected = null;
let previous = null;
let removing = false;

function draw(results) {
    const snapshot = JSON.stringify(results);
    if (snapshot !== previous) {
        previous = snapshot;
        const rows = document.createDocumentFragment();
        for (const result of results) {
            const row = document.createElement("tr");
            const subject = row.insertCell();
            subject.className = "subject";
            subject.textContent = result.subject || "(No subject)";

            const verdict = document.createElement("span");
            verdict.className = "verdict";
            if (result.verdict === "Possibly fake") verdict.classList.add("flagged");
            if (result.verdict === "Likely real") verdict.classList.add("likely");
            verdict.textContent = result.verdict;
            row.insertCell().append(verdict);

            const time = row.insertCell();
            time.className = "when";
            time.textContent = new Date(result.time).toLocaleString();

            const gmail = row.insertCell();
            gmail.className = "gmail";
            if (result.verdict === "Likely real" && result.gmail_id) {
                const link = document.createElement("a");
                link.className = "gmail-link";
                link.href = "https://mail.google.com/mail/u/0/#all/"
                    + encodeURIComponent(result.gmail_id);
                link.target = "_blank";
                link.rel = "noopener noreferrer";
                link.textContent = "Open in Gmail";
                link.setAttribute("aria-label", "Open in Gmail: " + subject.textContent);
                gmail.append(link);
            } else {
                gmail.textContent = "—";
            }

            const action = row.insertCell();
            action.className = "action";
            const button = document.createElement("button");
            button.type = "button";
            button.className = "remove-button";
            button.textContent = "Remove";
            button.setAttribute("aria-label", "Remove " + subject.textContent);
            button.addEventListener("click", () => {
                selected = result.gmail_id;
                document.querySelector("#remove-subject").textContent = subject.textContent;
                dialog.showModal();
                document.querySelector("#cancel-remove").focus();
            });
            action.append(button);
            rows.append(row);
        }
        body.replaceChildren(rows);
    }
    empty.hidden = results.length > 0;
    status.textContent = results.length + (results.length === 1 ? " result" : " results");
}

async function refresh() {
    const response = await fetch("/results", {cache: "no-store"});
    if (!response.ok) throw new Error("Results unavailable");
    const results = await response.json();
    if (!removing) draw(results);
}

async function poll() {
    try {
        if (!removing) await refresh();
    } catch {
        if (!removing) status.textContent = "Could not load results. Retrying…";
    } finally {
        setTimeout(poll, 2000);
    }
}

document.querySelector("#cancel-remove").addEventListener("click", () => dialog.close());
dialog.addEventListener("cancel", event => {
    if (removing) event.preventDefault();
});

confirmButton.addEventListener("click", async () => {
    if (removing || !selected) return;
    removing = true;
    confirmButton.disabled = true;
    document.querySelector("#cancel-remove").disabled = true;

    try {
        const response = await fetch("/results/remove", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({gmail_id: selected})
        });
        if (!response.ok) throw new Error("Removal failed");
        dialog.close();
        selected = null;
        removing = false;
        await refresh();
    } catch {
        const message = "Could not refresh results. Please try again.";
        if (dialog.open) {
            document.querySelector("#remove-subject").textContent =
                "Could not remove this result. Please try again.";
        } else {
            status.textContent = message;
        }
    } finally {
        removing = false;
        confirmButton.disabled = false;
        document.querySelector("#cancel-remove").disabled = false;
    }
});

poll();
</script>
</body>
</html>
"""


class DashboardHandler(BaseHTTPRequestHandler):
    def is_local_host(self):
        return f"http://{self.headers.get('Host', '')}" in LOCAL_ORIGINS

    def send_content(self, body, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data):
        self.send_content(json.dumps(data).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        if not self.is_local_host():
            self.send_error(403)
        elif self.path == "/":
            self.send_content(PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/results":
            self.send_json(read_results())
        else:
            self.send_error(404)

    def do_POST(self):
        if not self.is_local_host() or self.headers.get("Origin") not in LOCAL_ORIGINS:
            self.send_error(403)
            return
        if self.path != "/results/remove":
            self.send_error(404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(415)
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1024:
                raise ValueError
            payload = json.loads(self.rfile.read(size))
            gmail_id = payload.get("gmail_id") if isinstance(payload, dict) else None
            if not isinstance(gmail_id, str) or not 0 < len(gmail_id) <= 256:
                raise ValueError
        except ValueError:
            self.send_error(400)
            return

        self.send_json({"removed": remove_result(gmail_id)})

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    init_database()
    print("Dashboard: http://127.0.0.1:8000/", flush=True)
    with ThreadingHTTPServer(("127.0.0.1", 8000), DashboardHandler) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
