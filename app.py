from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import os
import requests
import html


# =========================================================
# CONFIG
# =========================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

print("========================================")
print("NIVA SURGERY BACKEND")
print("FLASK IS USING DB:", DB_PATH)
print("========================================")


# =========================================================
# FLASK APP
# =========================================================

app = Flask(__name__)


# =========================================================
# CORS
# =========================================================

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": "*"
        }
    },
    methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
    supports_credentials=False
)


# =========================================================
# DATABASE
# =========================================================

def get_db():

    conn = sqlite3.connect(DB_PATH)

    conn.row_factory = sqlite3.Row

    return conn


# =========================================================
# AUTOMATIC TABLE CREATION
# =========================================================

def create_required_tables():

    conn = None

    try:

        conn = sqlite3.connect(DB_PATH)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS web_leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                name TEXT NOT NULL,

                mobile TEXT NOT NULL,

                email TEXT DEFAULT '',

                service TEXT NOT NULL,

                message TEXT DEFAULT '',

                address TEXT DEFAULT '',

                payment_type TEXT DEFAULT 'Pay at Visit',

                status TEXT DEFAULT 'New',

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()

        print("DATABASE TABLE CHECK: web_leads OK")

    except Exception as error:

        print("DATABASE TABLE ERROR:", error)

    finally:

        if conn:
            conn.close()


# =========================================================
# CREATE TABLE WHEN SERVER STARTS
# =========================================================

create_required_tables()


# =========================================================
# TELEGRAM CONFIG
# =========================================================
#
# IMPORTANT:
# Add these in Railway Variables.
#
# NIVA_TELEGRAM_BOT_TOKEN = your NEW bot token
# NIVA_TELEGRAM_CHAT_ID  = your Telegram chat ID
#
# Do NOT put the bot token directly inside this file.
# =========================================================

TELEGRAM_BOT_TOKEN = os.getenv(
    "NIVA_TELEGRAM_BOT_TOKEN",
    ""
)

TELEGRAM_CHAT_ID = os.getenv(
    "NIVA_TELEGRAM_CHAT_ID",
    "8222983508"
)


# =========================================================
# TELEGRAM FUNCTION
# =========================================================

def send_telegram_lead(message):

    if not TELEGRAM_BOT_TOKEN:

        print("TELEGRAM ERROR: NIVA_TELEGRAM_BOT_TOKEN is missing")

        return False

    if not TELEGRAM_CHAT_ID:

        print("TELEGRAM ERROR: NIVA_TELEGRAM_CHAT_ID is missing")

        return False

    url = (
        f"https://api.telegram.org/"
        f"bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    )

    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }

    try:

        response = requests.post(
            url,
            json=payload,
            timeout=10
        )

        print(
            "TELEGRAM STATUS:",
            response.status_code
        )

        print(
            "TELEGRAM RESPONSE:",
            response.text
        )

        return response.ok

    except Exception as error:

        print(
            "TELEGRAM REQUEST ERROR:",
            error
        )

        return False


# =========================================================
# HEALTH CHECK
# =========================================================

@app.route("/", methods=["GET"])
def home():

    return jsonify({
        "success": True,
        "message": "Niva Surgery Backend is running"
    })


# =========================================================
# WEBSITE BOOKING API
# =========================================================

@app.route(
    "/api/web-leads",
    methods=["POST", "OPTIONS"]
)
def create_web_lead():

    # -----------------------------------------------------
    # CORS PREFLIGHT
    # -----------------------------------------------------

    if request.method == "OPTIONS":

        return jsonify({
            "success": True
        }), 200


    # -----------------------------------------------------
    # RECEIVE BOOKING
    # -----------------------------------------------------

    try:

        data = request.get_json(
            force=True
        ) or {}


        print("========================================")
        print("WEB BOOKING RECEIVED")
        print(data)
        print("========================================")


        # -------------------------------------------------
        # GET DATA
        # -------------------------------------------------

        name = str(
            data.get("name", "")
        ).strip()

        mobile_no = str(
            data.get("mobile_no", "")
        ).strip()

        email = str(
            data.get("email", "")
        ).strip()

        service = str(
            data.get("service", "")
        ).strip()

        message = str(
            data.get("message", "")
        ).strip()

        address = str(
            data.get("address", "")
        ).strip()


        # -------------------------------------------------
        # VALIDATION
        # -------------------------------------------------

        if not name:

            return jsonify({
                "success": False,
                "error": "Patient name is required"
            }), 400


        if not mobile_no:

            return jsonify({
                "success": False,
                "error": "Mobile number is required"
            }), 400


        if not mobile_no.isdigit():

            return jsonify({
                "success": False,
                "error": "Please enter a valid 10-digit mobile number"
            }), 400


        if len(mobile_no) != 10:

            return jsonify({
                "success": False,
                "error": "Please enter a valid 10-digit mobile number"
            }), 400


        if not service:

            return jsonify({
                "success": False,
                "error": "Service is required"
            }), 400


        # -------------------------------------------------
        # SAVE TO DATABASE
        # -------------------------------------------------

        conn = None

        try:

            conn = get_db()

            cursor = conn.cursor()


            cursor.execute("""
                INSERT INTO web_leads
                (
                    name,
                    mobile,
                    email,
                    service,
                    message,
                    address,
                    payment_type,
                    status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (

                name,
                mobile_no,
                email,
                service,
                message,
                address,
                "Pay at Visit",
                "New"

            ))


            lead_id = cursor.lastrowid

            conn.commit()


            print(
                "WEB BOOKING SAVED SUCCESSFULLY"
            )

            print(
                "LEAD ID:",
                lead_id
            )


        except Exception as db_error:

            if conn:

                conn.rollback()


            print(
                "DATABASE ERROR:",
                db_error
            )


            return jsonify({
                "success": False,
                "error": "Unable to save booking"
            }), 500


        finally:

            if conn:

                conn.close()


        # -------------------------------------------------
        # TELEGRAM MESSAGE
        # -------------------------------------------------

        telegram_name = html.escape(
            name
        )

        telegram_mobile = html.escape(
            mobile_no
        )

        telegram_address = html.escape(
            address or "Not provided"
        )

        telegram_service = html.escape(
            service
        )

        telegram_message = html.escape(
            message or "Website booking"
        )


        telegram_text = f"""
<b>🔔 NEW NIVA SURGERY BOOKING</b>

<b>👤 Patient</b>
{telegram_name}

<b>📱 Mobile</b>
{telegram_mobile}

<b>📍 Address</b>
{telegram_address}

<b>🧪 Service</b>
{telegram_service}

<b>💳 Payment</b>
Pay at Visit

<b>📝 Message</b>
{telegram_message}

<b>📌 Status</b>
New
""".strip()


        # -------------------------------------------------
        # SEND TELEGRAM
        # -------------------------------------------------

        telegram_sent = send_telegram_lead(
            telegram_text
        )


        if telegram_sent:

            print(
                "TELEGRAM LEAD SENT SUCCESSFULLY"
            )

        else:

            print(
                "TELEGRAM LEAD FAILED"
            )


        # -------------------------------------------------
        # FINAL SUCCESS
        # -------------------------------------------------

        return jsonify({

            "success": True,

            "message":
                "Booking submitted successfully",

            "lead_id":
                lead_id,

            "telegram_sent":
                telegram_sent

        }), 200


    except Exception as error:

        print(
            "BOOKING API ERROR:",
            error
        )


        return jsonify({

            "success": False,

            "error":
                "Unable to process booking"

        }), 500


# =========================================================
# START SERVER
# =========================================================

if __name__ == "__main__":

    port = int(
        os.environ.get(
            "PORT",
            5000
        )
    )

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False
    )