"""Bloridium web app – upload Blofeld dump, convert, ZIP + match score.

Layout like webpage.pdf: title "Bloridium Tool v<conversion>", upload form
(Select File / Convert), NOTE box, footer with untergeek.de / GitHub.
Background: webapp/static/bloridium-scaled.jpg (photo Iridium + Blofeld).

Local:   python3 webapp/app.py            ( then http://localhost:8000 )
Podman:  gunicorn -b 0.0.0.0:8000 app:app  (see webapp/Containerfile)

Env: DATA_DIR (default ./data), DATA_TTL_HOURS (default 1),
     FEEDBACK_TTL_HOURS (default 168), PORT (default 8000),
     FEEDBACK_MAIL_TO (default "" = no mail), SMTP_HOST (default
     host.containers.internal = the host via rootless-podman slirp4netns;
     slirp redirects it to host loopback, so postfix sees 127.0.0.1 and
     relays), SMTP_PORT (25), MAIL_FROM,
     SMTP_STARTTLS (0), SMTP_USER / SMTP_PASS (optional auth),
     MAIL_DROP_DIR (default "" = off; if set, mails are written there as .eml
     for a host-side submitter instead of SMTP),
     CLEANUP_INTERVAL_S (default 30), BLORIDIUM_CLEANUP_THREAD (default 1),
     MAX_SOUNDS (default 1024), MAX_SYSEX_MESSAGES (default 4096),
     UPLOAD_RATE_MAX (default 10), UPLOAD_RATE_WINDOW_S (default 600),
     BLORIDIUM_CORE_DIR / BLORIDIUM_TEMPLATE (see convert.py)
"""

from __future__ import annotations

import json
import os
import re
import shutil
import smtplib
import threading
import time
import uuid
from datetime import datetime, timezone
from email.message import EmailMessage
from html import escape
from pathlib import Path

from flask import Flask, abort, after_this_request, redirect, request, send_file
from werkzeug.utils import secure_filename

import convert
import matching
from ratelimit import SlidingWindowLimiter

TOKEN_RE = re.compile(r"[0-9a-f]{32}")

MAX_FEEDBACK_CHARS = 4000
FEEDBACK_ATTACHMENT_EXTS = {".zip", ".qpat", ".syx", ".bin", ".hex", ".mid", ".midi"}

PERMISSIONS_POLICY = ("camera=(), microphone=(), geolocation=(), payment=(), "
                      "usb=(), serial=(), midi=()")


def client_ip() -> str:
    """Client address for rate limiting.

    Apache's mod_proxy appends the real peer to X-Forwarded-For. Use the last
    entry so a client-supplied first entry cannot bypass the limit.
    """
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[-1].strip() or "unknown"
    return request.remote_addr or "unknown"

def footer(sim_ver: str) -> str:
    return ('<footer><strong>Read the blog post on <a href="https://www.untergeek.de/2026/11/bloridium-porting-blofeld-sounds-to-the-iridium/#more-6616">untergeek.de</a> &middot;</strong> '
            'Repository of conversion tools: '
            '<a href="https://github.com/untergeekDE/Bloridium">github.com/untergeekDE/Bloridium</a>'
            ' &middot; <a href="/privacy">Privacy</a>'
            ' &middot; <a href="https://www.untergeek.de/cc/">Imprint</a>'
            f' &middot; Bloridium v{convert.CONVERSION_VERSION} &middot; GPL-3.0'
            '<br><a href="/feedback">Feedback - what didn\'t work?</a></footer>')

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bloridium Tool v{conv}</title>
<style>
 body{{margin:0;min-height:100vh;font-family:system-ui,-apple-system,sans-serif;color:#1a1a1a;
   background:url('/static/bloridium-scaled.jpg') no-repeat center center fixed;
   background-size:cover}}
 .card{{max-width:780px;margin:3rem auto;background:rgba(255,255,255,.93);padding:1.4rem 1.8rem;
   border-radius:10px;box-shadow:0 3px 16px rgba(0,0,0,.45)}}
 h1{{margin:.1rem 0 .2rem;font-size:1.7rem}}
 h2{{font-size:1.15rem;margin:1.2rem 0 .3rem}}
 .sub{{margin:.1rem 0 1rem;color:#333;font-size:1.05rem}}
 form{{margin:1rem 0;padding:1rem;border:1px solid #bbb;border-radius:8px;background:#fafafa}}
 button{{font-size:1rem;padding:.45rem 1.2rem;border:1px solid #888;border-radius:6px;
   background:#eee;cursor:pointer}}
 button:hover{{background:#ddd}}
 .note{{background:#fff6d8;border:1px solid #d8b93c;border-radius:6px;padding:.55rem .8rem;
   font-size:.9rem;margin:.8rem 0}}
 footer{{font-size:.82rem;color:#555;margin-top:1.2rem}}
 table{{border-collapse:collapse;width:100%;margin:1rem 0;font-size:.88rem}}
 th,td{{border:1px solid #ccc;padding:.28rem .5rem;text-align:left}}
 th{{background:#f0f0f0}} .score{{font-weight:bold}}
 .exp{{background:#ffe0e0;border:1px solid #c66;border-radius:4px;padding:0 .35rem;
      font-size:.8em;font-weight:bold;color:#a00;vertical-align:middle}}
 .bar{{background:#e4e4e4;border-radius:3px;min-width:90px}}
 .bar>div{{background:#4a7ebb;height:.65rem;border-radius:3px}}
 .err{{color:#a00}} code{{background:#f2f2f2;padding:0 .3rem}}
</style></head><body><div class="card">
{body}
</div></body></html>"""

def index_body(score_note: str) -> str:
    return f"""
<h1>Bloridium Tool v{convert.CONVERSION_VERSION}</h1>
<p class="sub"><b>Convert Blofeld Sound Banks for the Iridium</b></p>
<p>Upload a Blofeld Midi Dump File (.SYX bank, e.g. from Sysex Librarian,
   single sound as .bin/.hex, or a .mid MIDI file containing SysEx sound dumps)</p>
<p>Download as a ZIP with Iridium *.qpat file(s) to import from SD or USB</p>
<form method="post" action="/upload" enctype="multipart/form-data">
  <input type="file" name="file" accept=".syx,.bin,.hex,.mid,.midi" required>
  <button type="submit">Convert</button>
</form>
<p class="note">Your file is processed in memory and deleted with the results
  directory after your one-time download (at the latest after one hour) &ndash;
  unless you press &ldquo;save for feedback&rdquo; on the results page, which
  keeps the original and the ZIP for up to seven days. Uploads are not used
  for training. See <a href="/privacy">Privacy</a>.</p>
<p class="note"><b>NOTE:</b> Due to a host of technical issues, the converted sound is a very
  crude approximation on what you get on the Blofeld. Use it as a starting point,
  not as a 1:1 representation.</p>
<p class="note">The predicted match score shown after conversion is {score_note}.</p>
{footer(_active_sim_version())}
"""


PRIVACY_BODY = """
<h1>Privacy</h1>
<p class="sub">Bloridium converter &ndash; bloridium.frankruft.de</p>

<p>This page explains what happens to the file you upload and to the data
produced while you use the converter.</p>

<h2>What we process</h2>
<ul>
<li><b>Your upload.</b> The MIDI/SysEx file you select is processed in memory
to convert it. It is written to disk only temporarily, inside the random
download-token directory, so that the optional &ldquo;save for feedback&rdquo;
button on the results page can attach it. That directory &ndash; including the
original file &ndash; is deleted after the one-time download or at the latest
after one hour. Only if you press that button is a copy kept longer, as
feedback for up to seven days (see below).</li>
<li><b>Mail notification.</b> When feedback is submitted, the operator is
notified by e-mail containing the message, contact (if given), file names and
the server reference. The mail never contains an IP address.</li>
<li><b>Generated files.</b> The ZIP (including <code>report.json</code> with
sound names, parameters and scores) is stored under a random link only so
that you can download it. It is deleted as soon as the ZIP has been sent to
your browser. If you never download it, it is deleted automatically after
one hour. The download link works once.</li>
<li><b>Server logs.</b> The web server records a truncated IP address (the
last IPv4 octet or IPv6 group is replaced by <code>xxx</code>), date and
time, the requested URL (including the random download token), HTTP status,
transferred bytes, referrer and user agent. This is used only to operate the
service and to detect abuse. Server logs are rotated and deleted according
to the server configuration.</li>
<li><b>Abuse protection.</b> Uploads are rate-limited per IP address. The
address is kept only in a short-lived in-memory counter for the rate-limit
window (default 10 minutes) and is not written to disk. Each upload may
contain at most 1024 sounds.</li>
</ul>

<h2>No training on your data</h2>
<p>Uploaded sounds are <b>not used for training</b> the similarity model and
are not used for any purpose other than producing your download. The random
forest model was trained on the operator's own A/B measurements, not on
user uploads.</p>

<h2>Cookies and tracking</h2>
<p>This service sets no cookies and uses no analytics, advertising, tracking
pixels, third-party fonts or CDNs. The page loads its background image from
this server. Links to external sites (for example the blog or GitHub) are
contacted only when you click them.</p>

<h2>Retention</h2>
<p>Uploads exist only in memory during the request. Generated ZIP/report
files are deleted after the one-time download, or after one hour if they are
never downloaded. Server logs are kept only for the period configured for
the web server and system logs and are then rotated out.</p>

<h2>Score</h2>
<p>The predicted match score is a rough estimate. It is not an automated
decision with legal effect.</p>

<h2>Feedback</h2>
<p>If you use the <a href="/feedback">feedback form</a> ("what didn't work?"),
your message, an optional contact address and an optional attached file (for
example the converted ZIP or the original dump) are stored on this server under
a random reference so that the problem can be reproduced and fixed. Feedback
is kept for up to seven days and then deleted automatically. It is
<b>not used for training</b>, and no IP address is stored with it. Without an
attachment, only the text is stored.</p>
<p>The results page also has a <b>save button</b> (&ldquo;save original +
converted sounds to server &amp; give feedback&rdquo;): with one click it
stores your original upload and the converted ZIP under a random reference
(same seven-day retention as feedback) and opens this form with that reference,
so you only have to describe what didn't work.</p>

<h2>Changes</h2>
<p>This page may be updated when the service changes. Last updated:
13 December 2026.</p>
"""


def _feedback_body(ref: str = "") -> str:
    """Feedback form. With `ref` (a feedback token created by /save/<token>),
    the already-saved files are attached and carried through as hidden field."""
    ref_input = f'<input type="hidden" name="ref" value="{ref}">' if ref else ""
    ref_note = (f'<p class="note">Your saved files (original upload + converted ZIP) are '
                f'attached to this feedback &ndash; reference <code>{escape(ref[:8])}</code>.</p>'
                if ref else "")
    return f"""
<h1>Feedback</h1>
<p class="sub">What didn't work? Tell us &ndash; you can attach the converted file.</p>
{ref_note}
<form method="post" action="/feedback" enctype="multipart/form-data">
  {ref_input}
  <p><label>What happened, what did you expect?<br>
    <textarea name="message" rows="6" maxlength="4000" required
      style="width:100%;font:inherit" placeholder="e.g. A043 sounds wrong after import on the Iridium"></textarea></label></p>
  <p><label>Attach another file (converted ZIP/.qpat or original dump) &ndash; optional<br>
    <input type="file" name="file" accept=".zip,.qpat,.syx,.bin,.hex,.mid,.midi"></label></p>
  <p><label>Contact (e-mail or handle) &ndash; optional, only if you want a reply<br>
    <input type="text" name="contact" maxlength="200" style="width:100%"></label></p>
  <button type="submit">Send feedback</button>
</form>
<p class="note">Message and attached file are stored on this server under a random
  reference for up to seven days so the problem can be reproduced &ndash; not used
  for training, no IP stored. See <a href="/privacy">Privacy</a>.</p>
<p><a href="/">back</a></p>
"""


def _active_sim_version() -> str:
    mpath = matching.resolve_model_path(os.environ.get("BLORIDIUM_MODEL"))
    return matching.SIMILARITY_VERSION if mpath else matching.PLACEHOLDER_VERSION


def _score_note() -> str:
    mpath = matching.resolve_model_path(os.environ.get("BLORIDIUM_MODEL"))
    if mpath:
        return (f'similarity v{matching.SIMILARITY_VERSION} &ndash; '
                '<b>experimental</b> random-forest prognosis '
                f'(model <code>{escape(mpath.name)}</code>, n=200 A/B measurements). '
                'It only knows the average level of a sound bank: on held-out data it '
                'does not explain the score of an individual sound (R&sup2; &asymp; 0.01), '
                'so it cannot tell a good conversion from a bad one &ndash; '
                '<b>trust your ears, not this number</b>')
    return (f'similarity v{matching.PLACEHOLDER_VERSION} &ndash; deterministic placeholder '
            '(no trained model found; set BLORIDIUM_MODEL to enable the RF prognosis)')


def start_cleanup_thread(app) -> threading.Thread | None:
    """Delete expired artifacts even when no requests arrive.

    The remaining TTL is short (1 h), so a request-triggered cleanup alone
    would not keep the privacy promise after a quiet period.
    """
    if os.environ.get("BLORIDIUM_CLEANUP_THREAD", "1") == "0":
        return None
    interval = float(os.environ.get("CLEANUP_INTERVAL_S", "30"))

    def loop():
        while True:
            time.sleep(interval)
            try:
                app.cleanup()
            except Exception:
                app.logger.exception("artifact cleanup failed")

    t = threading.Thread(target=loop, name="bloridium-cleanup", daemon=True)
    t.start()
    return t


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_UPLOAD_MB", "8")) * 1024 * 1024
    app.data_dir = Path(os.environ.get("DATA_DIR") or (Path(__file__).parent / "data"))
    app.data_dir.mkdir(parents=True, exist_ok=True)
    app.ttl_hours = float(os.environ.get("DATA_TTL_HOURS", "1"))
    app.feedback_ttl_hours = float(os.environ.get("FEEDBACK_TTL_HOURS", "168"))
    app.max_sounds = int(os.environ.get("MAX_SOUNDS", "1024"))
    app.max_messages = int(os.environ.get("MAX_SYSEX_MESSAGES", "4096"))
    app.upload_limiter = SlidingWindowLimiter(
        limit=int(os.environ.get("UPLOAD_RATE_MAX", "10")),
        window_s=float(os.environ.get("UPLOAD_RATE_WINDOW_S", "600")),
    )
    # Mail notification on new feedback (best effort, see send_feedback_mail).
    app.mail_to = os.environ.get("FEEDBACK_MAIL_TO", "").strip()
    app.smtp_host = os.environ.get("SMTP_HOST", "host.containers.internal")  # host via slirp4netns
    app.smtp_port = int(os.environ.get("SMTP_PORT", "25"))
    app.mail_from = os.environ.get("MAIL_FROM", "bloridium-web@localhost")
    app.smtp_starttls = os.environ.get("SMTP_STARTTLS", "0") == "1"
    app.smtp_user = os.environ.get("SMTP_USER", "")
    app.smtp_pass = os.environ.get("SMTP_PASS", "")
    drop = os.environ.get("MAIL_DROP_DIR", "").strip()
    app.mail_drop_dir = Path(drop) if drop else None

    def send_feedback_mail(fdir: Path, payload: dict) -> None:
        """Notify the operator about a new feedback entry.

        Best effort: a mail failure is logged but must never fail the
        request. The mail carries message/contact/file names and the server
        path of the entry – never an IP address (we do not store one).
        """
        if not app.mail_to:
            return
        files = payload.get("files") or ([payload["attachment"]] if payload.get("attachment") else [])
        msg = EmailMessage()
        msg["Subject"] = f"[bloridium] new feedback {fdir.name[:8]}"
        msg["From"] = app.mail_from
        msg["To"] = app.mail_to
        msg.set_content(
            "New feedback on the Bloridium converter.\n\n"
            f"reference: {fdir.name}\n"
            f"received:  {payload.get('received')}\n"
            f"contact:   {payload.get('contact') or '-'}\n"
            f"files:     {', '.join(files) if files else '-'}\n"
            f"on server: {fdir}\n\n"
            f"message:\n{payload.get('message') or '(none yet)'}\n")
        try:
            if app.mail_drop_dir is not None:
                # Drop the mail for a host-side submitter (systemd path unit
                # running `sendmail -t`): local submission is always authorized,
                # unlike SMTP relay from the container (on the server postfix
                # mynetworks is loopback-only, so relay from the container's
                # slirp address is rejected with 554).
                app.mail_drop_dir.mkdir(parents=True, exist_ok=True)
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                tmp = app.mail_drop_dir / f".{stamp}-{fdir.name[:8]}.{uuid.uuid4().hex}.tmp"
                tmp.write_bytes(msg.as_bytes())
                os.replace(tmp, app.mail_drop_dir / f"{stamp}-{fdir.name[:8]}.eml")
                return
            with smtplib.SMTP(app.smtp_host, app.smtp_port, timeout=10) as smtp:
                if app.smtp_starttls:
                    smtp.starttls()
                if app.smtp_user:
                    smtp.login(app.smtp_user, app.smtp_pass)
                smtp.send_message(msg)
        except Exception:
            app.logger.exception("feedback mail could not be sent")

    def page(body: str) -> str:
        return PAGE.format(conv=convert.CONVERSION_VERSION, body=body)

    app.cleanup_interval_s = float(os.environ.get("CLEANUP_INTERVAL_S", "30"))
    app._last_cleanup = 0.0

    def cleanup():
        """Delete upload dirs older than the TTL, feedback older than its TTL.

        Several gunicorn workers may run this at the same time, so every
        filesystem step tolerates the other worker having deleted the entry
        first (previously: FileNotFoundError -> HTTP 500 on a random request).
        The feedback/ container dir itself is never removed here, only its
        expired entries.
        """
        feedback_dir = app.data_dir / "feedback"
        cutoff = time.time() - app.ttl_hours * 3600
        for d in list(app.data_dir.iterdir()):
            if d == feedback_dir:
                continue
            try:
                if d.is_dir() and d.stat().st_mtime < cutoff:
                    shutil.rmtree(d, ignore_errors=True)
            except FileNotFoundError:
                continue
        if feedback_dir.is_dir():
            fb_cutoff = time.time() - app.feedback_ttl_hours * 3600
            for d in list(feedback_dir.iterdir()):
                try:
                    if d.is_dir() and d.stat().st_mtime < fb_cutoff:
                        shutil.rmtree(d, ignore_errors=True)
                except FileNotFoundError:
                    continue

    @app.before_request
    def _cleanup():
        # at most once per interval per worker instead of on every request
        now = time.time()
        if now - app._last_cleanup >= app.cleanup_interval_s:
            app._last_cleanup = now
            app.cleanup()

    app.cleanup = cleanup
    app.cleanup_thread = start_cleanup_thread(app)

    @app.errorhandler(413)
    def too_large(e):
        return page(f'<p class="err">Upload too large '
                    f'(limit {app.config["MAX_CONTENT_LENGTH"] // 1024 // 1024} MB).</p>'
                    f'<p><a href="/">back</a></p>'), 413

    @app.get("/")
    def index():
        return page(index_body(_score_note()))

    @app.get("/privacy")
    def privacy():
        return page(PRIVACY_BODY)

    @app.route("/feedback", methods=["GET", "POST"])
    def feedback():
        if request.method == "GET":
            ref = request.args.get("ref", "")
            if ref:
                if not TOKEN_RE.fullmatch(ref) \
                        or not (app.data_dir / "feedback" / ref / "feedback.json").exists():
                    abort(404)
            return page(_feedback_body(ref) + footer(_active_sim_version()))

        allowed, retry_after = app.upload_limiter.allow(client_ip())
        if not allowed:
            return (page(f'<p class="err">Too many requests from your address. '
                         f'Please try again in {retry_after} seconds.</p>'
                         '<p><a href="/">back</a></p>'), 429,
                    {"Retry-After": str(retry_after)})

        message = (request.form.get("message") or "").strip()
        if not message:
            return page('<p class="err">Please describe what didn\'t work.</p>'
                        '<p><a href="/feedback">back</a></p>'), 400
        if len(message) > MAX_FEEDBACK_CHARS:
            return page(f'<p class="err">Message too long '
                        f'(limit {MAX_FEEDBACK_CHARS} characters).</p>'
                        '<p><a href="/feedback">back</a></p>'), 400
        contact = (request.form.get("contact") or "").strip()[:200]

        # A valid `ref` continues an auto-saved entry (see /save/<token>);
        # otherwise a new feedback entry is created.
        ref = (request.form.get("ref") or "").strip()
        created = False
        if ref:
            if not TOKEN_RE.fullmatch(ref):
                return page('<p class="err">Invalid feedback reference.</p>'
                            '<p><a href="/feedback">back</a></p>'), 400
            fdir = app.data_dir / "feedback" / ref
            if not (fdir / "feedback.json").exists():
                return page('<p class="err">Unknown feedback reference.</p>'
                            '<p><a href="/feedback">back</a></p>'), 404
            payload = json.loads((fdir / "feedback.json").read_text(encoding="utf-8"))
        else:
            fdir = app.data_dir / "feedback" / uuid.uuid4().hex
            fdir.mkdir(parents=True)
            created = True
            payload = {"received": None, "message": None, "contact": None, "attachment": None}

        f = request.files.get("file")
        if f is not None and f.filename:
            if Path(f.filename).suffix.lower() not in FEEDBACK_ATTACHMENT_EXTS:
                if created:
                    shutil.rmtree(fdir, ignore_errors=True)
                return page('<p class="err">Attachment type not allowed '
                            '(allowed: ' + ", ".join(sorted(FEEDBACK_ATTACHMENT_EXTS)) + ').</p>'
                            '<p><a href="/feedback">back</a></p>'), 400
            attachment = secure_filename(f.filename) or "attachment"
            f.save(fdir / attachment)
            payload["attachment"] = attachment

        payload["received"] = datetime.now(timezone.utc).isoformat()
        payload["message"] = message
        payload["contact"] = contact or None
        (fdir / "feedback.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        # Deliberately no IP address in the stored payload (see /privacy).
        send_feedback_mail(fdir, payload)
        return page(f"""
<h1>Thank you</h1>
<p>Your feedback was received. Reference: <code>{fdir.name[:8]}</code></p>
<p class="note">Stored on this server for up to seven days, then deleted
  automatically. Not used for training. See <a href="/privacy">Privacy</a>.</p>
<p><a href="/">back</a></p>
{footer(_active_sim_version())}""")

    @app.post("/save/<token>")
    def save_for_feedback(token):
        """One-click save from the results page: copy the original upload and
        the converted ZIP into a feedback entry, then open /feedback?ref=…
        so the user only has to describe what didn't work."""
        if not TOKEN_RE.fullmatch(token):
            abort(404)
        tdir = app.data_dir / token
        if not (tdir / "result.zip").exists():
            abort(404)
        allowed, retry_after = app.upload_limiter.allow(client_ip())
        if not allowed:
            return (page(f'<p class="err">Too many requests from your address. '
                         f'Please try again in {retry_after} seconds.</p>'
                         '<p><a href="/">back</a></p>'), 429,
                    {"Retry-After": str(retry_after)})
        fdir = app.data_dir / "feedback" / uuid.uuid4().hex
        fdir.mkdir(parents=True)
        files = ["result.zip"]
        shutil.copy2(tdir / "result.zip", fdir / "result.zip")
        orig = next((p for p in tdir.iterdir() if p.name.startswith("original-")), None)
        if orig is not None:
            shutil.copy2(orig, fdir / orig.name)
            files.append(orig.name)
        payload = {
            "received": datetime.now(timezone.utc).isoformat(),
            "message": None,
            "contact": None,
            "auto_save": True,
            "files": files,
        }
        (fdir / "feedback.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return redirect(f"/feedback?ref={fdir.name}", code=303)

    @app.get("/health")
    def health():
        return "ok\n"

    @app.post("/upload")
    def upload():
        allowed, retry_after = app.upload_limiter.allow(client_ip())
        if not allowed:
            return (page(f'<p class="err">Too many uploads from your address. '
                         f'Please try again in {retry_after} seconds.</p>'
                         '<p><a href="/">back</a></p>'), 429,
                    {"Retry-After": str(retry_after)})

        f = request.files.get("file")
        if f is None or not f.filename:
            return page('<p class="err">No file selected.</p><p><a href="/">back</a></p>'), 400
        data = f.read()
        try:
            report = convert.process_upload(
                f.filename, data, app.data_dir,
                model_path=os.environ.get("BLORIDIUM_MODEL"),
                max_sounds=app.max_sounds, max_messages=app.max_messages)
        except convert.UploadError as e:
            return page(f'<p class="err">Invalid upload: {escape(str(e))}</p>'
                        '<p><a href="/">back</a></p>'), 400
        # Keep the original next to the result so the "save for feedback"
        # button on the results page can attach it. It is deleted together
        # with the token dir after the one-time download or after the TTL.
        orig = secure_filename(f.filename) or "original"
        (app.data_dir / report["token"] / f"original-{orig}").write_bytes(data)
        return page(_results_html(report))

    @app.get("/download/<token>")
    def download(token):
        if not TOKEN_RE.fullmatch(token):
            abort(404)
        tdir = app.data_dir / token
        if not (tdir / "result.zip").exists():
            abort(404)
        # Claim the token atomically: the second concurrent request gets 404.
        # The unique suffix avoids colliding with a stale directory from a
        # crashed earlier download.
        sending = app.data_dir / f".{token}.{uuid.uuid4().hex}.sending"
        try:
            os.rename(tdir, sending)
        except OSError:
            abort(404)
        try:
            # send_file opens the file now; unlinking it before the response
            # has been transmitted is safe on Unix (deployment) because the
            # open descriptor keeps the data readable.
            resp = send_file(sending / "result.zip", as_attachment=True,
                             download_name=_zip_name(sending))
        except Exception:
            shutil.rmtree(sending, ignore_errors=True)
            raise

        @after_this_request
        def _delete_after_download(response):
            shutil.rmtree(sending, ignore_errors=True)
            return response

        return resp

    @app.after_request
    def _headers(response):
        response.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        if request.endpoint in {"upload", "download", "feedback", "save_for_feedback"}:
            response.headers["Cache-Control"] = "no-store"
        return response

    return app


def _zip_name(tdir: Path) -> str:
    import json
    try:
        return json.loads((tdir / "report.json").read_text(encoding="utf-8")).get("zip_name") \
            or "bloridium.zip"
    except Exception:
        return "bloridium.zip"


def _results_html(report: dict) -> str:
    rows = []
    for s in report["sounds"]:
        pens = "; ".join(s.get("penalties") or []) or "–"
        if s.get("std") is not None:
            pens = f"±{s['std']} (RF tree std); " + pens
        width = max(2, round(s["score"]))
        rows.append(
            f"<tr><td><code>{escape(s['location'])}</code></td>"
            f"<td>{escape(s['name'])}</td><td>{escape(s['category'])}</td>"
            f'<td class="score" title="{escape(pens)}">{s["score"]:.1f}</td>'
            f'<td class="bar"><div style="width:{width}%"></div></td>'
            f'<td title="{escape(", ".join(s["unmapped"]))}">{len(s["unmapped"])}</td></tr>')
    errs = "".join(f'<li>Message {e["index"]}: {escape(e["error"])}</li>'
                   for e in report.get("errors", []))
    matcher = escape(report.get("matcher") or "")
    model = f", model <code>{escape(Path(report['model']).name)}</code>" if report.get("model") else ""
    return f"""
<h1>Bloridium Tool v{convert.CONVERSION_VERSION}</h1>
<p class="sub">Results for <code>{escape(report['source_file'])}</code>:
  {report['num_sounds']} sounds converted, {report['num_errors']} errors,
  {report['skipped_messages']} non-sound messages skipped &ndash;
  avg predicted score <b>{report['avg_score']:.1f}</b>
  <span class="exp">experimental</span>
  (similarity {escape(report.get('similarity_version', ''))}, {matcher}{model})</p>
<p><a href="/download/{report['token']}"><button>Download ZIP ({escape(report['zip_name'])})</button></a></p>
<p class="note">One-time download: the ZIP is deleted from the server after it
has been sent, and at the latest after one hour. report.json is inside the ZIP.
Keep this page open if you would like to give feedback and save your sounds to
the server for comparison.</p>
<form method="post" action="/save/{report['token']}" style="margin:.4rem 0">
  <button type="submit">Save original + converted sounds to server &amp; give feedback</button>
</form>
<p>Something not right with the conversion? <a href="/feedback">Feedback - what didn't work?</a>
&ndash; you can attach the converted ZIP there.</p>
<table><tr><th>Loc</th><th>Name</th><th>Category</th><th>Score</th><th></th>
<th>not in MIDI map</th></tr>
{''.join(rows)}
</table>
{('<p class="err"><b>Errors:</b></p><ul>' + errs + '</ul>') if errs else ''}
<p><a href="/">Convert another file</a></p>
{footer(report.get('similarity_version', '').lstrip('v'))}
"""


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
