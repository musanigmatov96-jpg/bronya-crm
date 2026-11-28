import os
import json
import requests
from flask import Flask, request

app = Flask(__name__)

TOKEN = os.environ["BOT_TOKEN"]
APP_URL = os.environ["APP_URL"].rstrip("/")
API = f"https://api.telegram.org/bot{TOKEN}"
DB = "bronya_data.json"

def load_data():
    try:
        with open(DB, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {
            "group": None,
            "rop": None,
            "danil": None,
            "dilshod": None,
            "next": 0,
            "leads": {}
        }

data = load_data()

def save():
    with open(DB, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

def tg(method, payload):
    return requests.post(f"{API}/{method}", json=payload, timeout=20).json()

def send(chat, text, keyboard=None):
    p = {"chat_id": chat, "text": text}
    if keyboard:
        p["reply_markup"] = {"inline_keyboard": keyboard}
    return tg("sendMessage", p)

def buttons(lead_id):
    statuses = ["Связался", "Перезвонить", "Записан", "Продажа", "Отказ"]
    return [[{"text": s, "callback_data": f"s:{lead_id}:{s}"}]
            for s in statuses]

def handle(update):
    msg = update.get("message")
    if msg:
        chat = msg["chat"]["id"]
        uid = msg["from"]["id"]
        text = msg.get("text") or msg.get("caption") or ""

        if text.startswith("/whoami"):
            send(chat, f"Ваш Telegram ID: {uid}")
            return

        if chat == data["group"]:
            if text.startswith("/setrop"):
                data["rop"] = uid
                save()
                send(chat, "Вы назначены руководителем CRM.")
                return

            if text.startswith("/setdanil"):
                data["danil"] = uid
                save()
                send(chat, "Данил зарегистрирован в CRM.")
                return

            if text.startswith("/setdilshod"):
                data["dilshod"] = uid
                save()
                send(chat, "Дильшод зарегистрирован в CRM.")
                return

        if text.startswith("/start"):
            send(chat, "Bronya CRM работает. Для проверки отправьте /whoami.")
            return

        if chat < 0 and not text.startswith("/"):
            data["group"] = chat

            if not data["danil"] or not data["dilshod"]:
                save()
                send(chat, "Сначала зарегистрируйте участников командами /setrop, /setdanil и /setdilshod.")
                return

            manager = "danil" if data["next"] % 2 == 0 else "dilshod"
            name = "Данил" if manager == "danil" else "Дильшод"
            data["next"] += 1

            lead_id = str(len(data["leads"]) + 1)
            card = (
                f"НОВЫЙ ЛИД №{lead_id}\n"
                f"Ответственный: {name}\n"
                f"Статус: Новый\n\n{text}"
            )

            result = send(chat, card, buttons(lead_id))
            if result.get("ok"):
                data["leads"][lead_id] = {
                    "manager": data[manager],
                    "name": name,
                    "status": "Новый",
                    "text": text,
                    "message_id": result["result"]["message_id"]
                }
                save()

    cq = update.get("callback_query")
    if cq:
        uid = cq["from"]["id"]
        chat = cq["message"]["chat"]["id"]
        message_id = cq["message"]["message_id"]
        _, lead_id, status = cq["data"].split(":", 2)
        lead = data["leads"].get(lead_id)

        if not lead:
            tg("answerCallbackQuery", {
                "callback_query_id": cq["id"],
                "text": "Лид не найден."
            })
            return

        if uid not in [data["rop"], lead["manager"]]:
            tg("answerCallbackQuery", {
                "callback_query_id": cq["id"],
                "text": "У вас нет прав менять этот лид."
            })
            return

        lead["status"] = status
        save()

        new_text = (
            f"ЛИД №{lead_id}\n"
            f"Ответственный: {lead['name']}\n"
            f"Статус: {status}\n\n{lead['text']}"
        )
        tg("editMessageText", {
            "chat_id": chat,
            "message_id": message_id,
            "text": new_text,
            "reply_markup": {"inline_keyboard": buttons(lead_id)}
        })
        tg("answerCallbackQuery", {
            "callback_query_id": cq["id"],
            "text": "Статус обновлён."
        })

@app.route("/")
def home():
    return "Bronya CRM is running"

@app.route("/webhook", methods=["POST"])
def webhook():
    handle(request.get_json(force=True))
    return "OK"

@app.route("/health")
def health():
    return "OK"

if APP_URL:
    print("APP_URL:", APP_URL)
    print("setWebhook:", tg("setWebhook", {"url": APP_URL + "/webhook"}))
    print("Webhook info:", tg("getWebhookInfo", {}))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
