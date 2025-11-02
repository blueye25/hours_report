import os
from datetime import datetime
from fastapi import FastAPI, Request
from starlette.responses import JSONResponse, PlainTextResponse
from backend.db import SessionLocal, Report, Conversation
from backend.nlu_stub import parse_report
from dotenv import load_dotenv


load_dotenv()
app = FastAPI(title="VoiceWork Backend", version="1.0")
MODE = os.getenv("WHATSAPP_MODE", "mock")
TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER")


def _send_twilio_message(sender: str, body: str) -> None:
    if MODE == "twilio" and TWILIO_SID and TWILIO_TOKEN and TWILIO_NUMBER:
        try:
            from twilio.rest import Client

            client = Client(TWILIO_SID, TWILIO_TOKEN)
            client.messages.create(from_=TWILIO_NUMBER, to=f"whatsapp:{sender}", body=body)
        except Exception as e:
            print(f"⚠️ שגיאה בשליחת הודעה ל-{sender}: {e}")
    else:
        print(f"[MOCK SEND to {sender}] {body}")


def _detect_approval_command(text: str) -> str | None:
    if not text:
        return None
    t = text.strip().lower()
    # Reject first to avoid matching "מאשר" inside "לא מאשר"
    if "לא מאשר" in t or "לא מאשרת" in t or "דוחה" in t:
        return "reject"
    if "מאשר" in t or "מאשרת" in t:
        return "approve"
    return None


PROMPTS = {
    "start": "מתחילים דיווח חדש. מה שם הלקוח? (אפשר 'ביטול' או 'חזור')",
    "ask_customer": "מה שם הלקוח?",
    "ask_date": "מה תאריך הפגישה? (DD/MM/YYYY)",
    "ask_hours": "כמה שעות? (מספר או מילולי, למשל 'שעה וחצי')",
    "ask_description": "תיאור הפגישה בקצרה:",
    "summary": "בדיקה: {customer} | {date} | {hours} שעות | {description}\nלאישור רשום: מאשר / לא מאשר",
    "cancelled": "ביטלתי את הדיווח.",
    "back": "חוזרים שאלה אחת אחורה.",
    "ask_query": "שאל בשפה חופשית",
    "help": "כתוב 'דיווח חדש' כדי להתחיל, או 'שאלה' לשאילתות."
}


def _parse_date_ddmmyyyy(text: str) -> str | None:
    parts = text.strip().split("/")
    if len(parts) != 3:
        return None
    dd, mm, yyyy = parts
    if not (dd.isdigit() and mm.isdigit() and yyyy.isdigit() and len(yyyy) == 4):
        return None
    try:
        d = int(dd); m = int(mm); y = int(yyyy)
        if not (1 <= d <= 31 and 1 <= m <= 12 and 1900 <= y <= 2100):
            return None
    except ValueError:
        return None
    return f"{yyyy.zfill(4)}-{mm.zfill(2)}-{dd.zfill(2)}"


def _extract_hours_from_text(text: str) -> float | None:
    parsed = parse_report(text)
    return parsed.get("hours")


@app.post("/webhook")
async def webhook(request: Request):
    try:
        # Support JSON (mock) and x-www-form-urlencoded (Twilio)
        sender = "לא ידוע"
        body_text = None
        
        # Parse based on Content-Type
        content_type = (request.headers.get("content-type") or "").lower()
        if "application/json" in content_type:
            data = await request.json()
            if isinstance(data, dict):
                sender = str(data.get("sender") or sender)
                audio_url = str(data.get("audio_url") or audio_url)
        else:
            # Forms: x-www-form-urlencoded or multipart/form-data
            form = await request.form()
            if form:
                tw_from = form.get("From") or form.get("WaId")
                if tw_from:
                    sender = str(tw_from).replace("whatsapp:", "")
                body_text = form.get("Body") or body_text
        
        print(f"🎧 התקבלה הודעה מ-{sender} | מצב: {MODE}")
        # Text-only flow
        text = body_text or ""
        print(f"📝 {text}")

        # State machine for new flow
        db = SessionLocal()
        try:
            conv = (
                db.query(Conversation)
                .filter(Conversation.sender == sender)
                .order_by(Conversation.id.desc())
                .first()
            )
            now = datetime.now()
            active = None
            if conv and (now - conv.updated_at).total_seconds() <= 15 * 60:
                active = conv

            t_low = text.strip().lower()

            if t_low in {"ביטול", "בטל"} and active:
                db.delete(active)
                db.commit()
                _send_twilio_message(sender, PROMPTS["cancelled"])
                return JSONResponse({"status": "ok", "cancelled": True}, status_code=200)

            if t_low == "חזור" and active:
                import json as _json
                data = _json.loads(active.data_json or "{}")
                order = ["ask_customer", "ask_date", "ask_hours", "ask_description"]
                if active.state in order:
                    idx = order.index(active.state)
                    prev_state = order[max(0, idx - 1)]
                else:
                    prev_state = "ask_customer"
                active.state = prev_state
                active.updated_at = now
                db.commit()
                _send_twilio_message(sender, PROMPTS["back"] + "\n" + PROMPTS[prev_state])
                return JSONResponse({"status": "ok", "back": True}, status_code=200)

            if t_low == "דיווח חדש":
                new_conv = Conversation(sender=sender, state="ask_customer", data_json="{}", updated_at=now)
                db.add(new_conv)
                db.commit()
                _send_twilio_message(sender, PROMPTS["start"])
                return JSONResponse({"status": "ok", "flow": "new_report"}, status_code=200)

            if t_low == "שאלה":
                new_conv = Conversation(sender=sender, state="await_query", data_json="{}", updated_at=now)
                db.add(new_conv)
                db.commit()
                _send_twilio_message(sender, PROMPTS["ask_query"])
                return JSONResponse({"status": "ok", "flow": "query"}, status_code=200)

            if active:
                import json as _json
                data = _json.loads(active.data_json or "{}")
                if active.state == "ask_customer":
                    data["customer"] = text.strip()
                    active.state = "ask_date"
                    active.data_json = _json.dumps(data, ensure_ascii=False)
                    active.updated_at = now
                    db.commit()
                    _send_twilio_message(sender, PROMPTS["ask_date"])
                    return JSONResponse({"status": "ok"}, status_code=200)

                if active.state == "ask_date":
                    iso = _parse_date_ddmmyyyy(text)
                    if not iso:
                        _send_twilio_message(sender, "פורמט תאריך לא תקין. כתוב DD/MM/YYYY")
                        return JSONResponse({"status": "ok"}, status_code=200)
                    data["meeting_date"] = iso
                    active.state = "ask_hours"
                    active.data_json = _json.dumps(data, ensure_ascii=False)
                    active.updated_at = now
                    db.commit()
                    _send_twilio_message(sender, PROMPTS["ask_hours"])
                    return JSONResponse({"status": "ok"}, status_code=200)

                if active.state == "ask_hours":
                    hours = None
                    try:
                        hours = float(str(text).replace(",", "."))
                    except ValueError:
                        hours = _extract_hours_from_text(text)
                    if hours is None or hours <= 0:
                        _send_twilio_message(sender, "מספר שעות לא תקין. נסה שוב (למשל 1.5 או 'שעה וחצי')")
                        return JSONResponse({"status": "ok"}, status_code=200)
                    data["hours"] = float(hours)
                    active.state = "ask_description"
                    active.data_json = _json.dumps(data, ensure_ascii=False)
                    active.updated_at = now
                    db.commit()
                    _send_twilio_message(sender, PROMPTS["ask_description"])
                    return JSONResponse({"status": "ok"}, status_code=200)

                if active.state == "ask_description":
                    data["description"] = text.strip()
                    active.state = "await_approval"
                    active.data_json = _json.dumps(data, ensure_ascii=False)
                    active.updated_at = now
                    db.commit()
                    msg = PROMPTS["summary"].format(
                        customer=data.get("customer", ""),
                        date=data.get("meeting_date", ""),
                        hours=data.get("hours", ""),
                        description=data.get("description", ""),
                    )
                    _send_twilio_message(sender, msg)
                    return JSONResponse({"status": "ok"}, status_code=200)

                if active.state == "await_approval":
                    cmd = _detect_approval_command(text)
                    if cmd == "approve":
                        new_report = Report(
                            sender=sender,
                            customer=data.get("customer"),
                            description=data.get("description"),
                            meeting_date=data.get("meeting_date"),
                            hours=data.get("hours"),
                            status="מאושר",
                            created_at=datetime.now(),
                        )
                        db.add(new_report)
                        db.delete(active)
                        db.commit()
                        _send_twilio_message(sender, "נשמר! תודה.")
                        return JSONResponse({"status": "ok", "saved": True, "id": new_report.id}, status_code=200)
                    elif cmd == "reject":
                        db.delete(active)
                        db.commit()
                        _send_twilio_message(sender, PROMPTS["cancelled"])
                        return JSONResponse({"status": "ok", "saved": False}, status_code=200)
                    else:
                        _send_twilio_message(sender, "נא לרשום: מאשר / לא מאשר")
                        return JSONResponse({"status": "ok"}, status_code=200)

                if active.state == "await_query":
                    answer = _handle_simple_query(db, sender, text)
                    _send_twilio_message(sender, answer)
                    active.updated_at = now
                    db.commit()
                    return JSONResponse({"status": "ok", "query": True}, status_code=200)

            _send_twilio_message(sender, PROMPTS["help"])
            return JSONResponse({"status": "ok"}, status_code=200)
        finally:
            db.close()

    except Exception as exc:
        # Never fail Twilio webhook: log and acknowledge
        print(f"⚠️ webhook error: {exc}")
        return PlainTextResponse("OK", status_code=200)


def _handle_simple_query(db: SessionLocal, sender: str, text: str) -> str:
    t = text.strip()
    low = t.lower()
    try:
        if "השבוע" in low and "שעות" in low:
            from datetime import date, timedelta
            since = date.today() - timedelta(days=6)
            total = 0.0
            for r in db.query(Report).all():
                try:
                    if r.meeting_date and r.hours is not None:
                        d = datetime.fromisoformat(r.meeting_date).date()
                        if d >= since:
                            total += r.hours
                except Exception:
                    continue
            return f"סך שעות בשבוע האחרון: {total:.2f}"
        if "חודש" in low and "שעות" in low:
            today = datetime.now().date()
            prefix = f"{today.year}-{str(today.month).zfill(2)}"
            total = sum((r.hours or 0.0) for r in db.query(Report).filter(Report.meeting_date.like(f"{prefix}-%")).all())
            return f"סך שעות בחודש הנוכחי: {total:.2f}"
        if "הדיווחים של" in t or "הדוחות של" in t or "של הלקוח" in t:
            name = t.split("של", 1)[1].strip()
            rows = db.query(Report).filter(Report.customer.like(f"%{name}%")).order_by(Report.id.desc()).limit(5).all()
            if not rows:
                return "לא נמצאו דיווחים עבור הלקוח המבוקש."
            lines = [f"#{r.id} | {r.meeting_date or ''} | {r.hours or 0}ש | {r.description}" for r in rows]
            return "\n".join(lines)
    except Exception as e:
        return f"לא הצלחתי לעבד את השאלה: {e}"
    return "לא הבנתי את השאלה. דוגמאות: 'כמה שעות עשיתי השבוע', 'כמה שעות בחודש', 'הדיווחים של דניאל'."


