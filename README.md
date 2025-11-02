# VoiceWork – מערכת דיווח שעות ב־WhatsApp (FastAPI + Twilio)

פרויקט זה מממש מערכת דיווח שעות מלאה מבוססת הודעות WhatsApp. המשתמש מקליד “דיווח חדש” ומקבל סדרת שאלות עד לשמירה ב־SQLite, או מקליד “שאלה” לשאילתות חופשיות על דיווחים קודמים. כל התקשורת מתבצעת דרך Twilio. המערכת בעברית מלאה.

## 📦 תכולה ותיקיות

```
hours_report/
├── backend/
│   ├── main.py            # FastAPI + לוגיקת ה־flow וה־webhook
│   ├── db.py              # מודלים (SQLAlchemy) + מיגרציות אוטומטיות
│   └── voicework.db       # מסד נתונים SQLite (נוצר אוטומטית, לא מועלה ל־git)
├── crew/                  # קבצי YAML קונספטואליים של צוות/סוכנים (תיעוד ארכיטקטוני)
├── .env.example           # דוגמה למשתני סביבה
├── requirements.txt       # חבילות פייתון
└── README.md              # קובץ זה
```

## ⚙️ דרישות והתקנה

1) התקן פייתון 3.10–3.13 והכן סביבת venv:
```bash
python -m venv .venv
```
Windows PowerShell:
```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2) צור `.env` על בסיס `.env.example`:
```
WHATSAPP_MODE=twilio   # או mock
OPENAI_API_KEY=sk-xxxxxx
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxx
TWILIO_WHATSAPP_NUMBER=whatsapp:+1XXXXXXXXXX
```

## ▶️ הרצה מקומית

1) הפעל את השרת:
```bash
uvicorn backend.main:app --reload
```

2) חשוף את הפורט לציבור עם ngrok:
```bash
ngrok http 8000
```
קח את כתובת ה־HTTPS והגדר ב־Twilio (WhatsApp Sandbox/Number) תחת:
`When a message comes in` → `https://<NGROK>/webhook` (POST)

## 💬 Flow דיווח טקסטואלי (ללא קול)

- “דיווח חדש” → המערכת תשאל ברצף:
  1) שם הלקוח
  2) תאריך הפגישה (DD/MM/YYYY)
  3) כמות השעות (לדוגמה 1.5 או “שעה וחצי”)
  4) תיאור הפגישה
  בסוף יוצג סיכום לאישור. “מאשר” ישמור את הדיווח, “לא מאשר” יבטל. יש תמיכה ב־“חזור” (שאלה קודמת) ו־“ביטול”. טיימאאוט שיחה: 15 דקות.

- “שאלה” → תקבל “שאל בשפה חופשית” ותוכל לשאול:
  - “כמה שעות עשיתי השבוע/בחודש?”
  - “הדיווחים של <שם לקוח>” (מציג עד 5 אחרונים)

כל הודעה ב־WhatsApp מנותבת ל־`POST /webhook` (טופס x-www-form-urlencoded מטוויליו או JSON במצב בדיקות). ה־endpoint תמיד מחזיר 200.

## 🗄️ מסד נתונים

- `reports` (id, sender, customer, meeting_date, hours, description, status, created_at)
- `conversations` לניהול מצב השיחה (sender, state, data_json, updated_at)

מיגרציה אוטומטית רצה בעליית השרת ומוסיפה עמודות חסרות (`meeting_date`, `hours`).

## 🧩 טכנולוגיות

- FastAPI, Uvicorn
- Twilio WhatsApp API
- SQLite + SQLAlchemy
- python-dotenv

## 🚀 בדיקה מהירה (ללא Twilio)

אפשר לשלוח JSON ישיר:
```bash
curl -X POST http://127.0.0.1:8000/webhook \
  -H "Content-Type: application/json" \
  -d '{"sender":"0521234567","audio_url":null}'
```
או לדמות form כמו Twilio דרך ngrok/PowerShell.

## 👥 צוות הפיתוח

- רותם שחק – מוביל פיתוח, ארכיטקטורת מערכת ו־AI Flow  
- תומר לוי – פיתוח Backend ואינטגרציה עם Twilio  
- גבריאל ברנשטיין – ניהול בסיס נתונים ודשבורד  
- מורה מנחה: יונתן זוהרי

🔗 **קישור לפרויקט:** [VoiceWork Repository](https://github.com/rotemshachak/VoiceWork)