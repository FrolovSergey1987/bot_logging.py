import os
import telebot
from telebot import types
import pandas as pd
from datetime import datetime
from flask import Flask, request

# Ваш рабочий токен бота
TOKEN = "8750579461:AAGcVV1sXVKzJciehp6p_1NXHXedIQyREbo"
bot = telebot.TeleBot(TOKEN, threaded=False)

app = Flask(__name__)

# Файл Excel будет сохраняться на диске сервера
EXCEL_FILE = "match_results.xlsx"

# Временное хранилище шагов пользователей
user_steps = {}

def save_to_excel(tg_user, fio, team1, team2, match_outcome, score):
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    new_data = {
        "Дата и Время": [current_time],
        "Telegram-Ник": [tg_user],
        "ФИО": [fio],
        "Команда 1": [team1],
        "Команда 2": [team2],
        "Исход матча": [match_outcome],
        "Точный счет": [score]
    }
    df_new = pd.DataFrame(new_data)
    if os.path.exists(EXCEL_FILE):
        try:
            df_existing = pd.read_excel(EXCEL_FILE)
            df_combined = pd.concat([df_existing, df_new], ignore_index=True)
        except Exception:
            df_combined = df_new
    else:
        df_combined = df_new
    df_combined.to_excel(EXCEL_FILE, index=False)

@app.route('/' + TOKEN, methods=['POST'])
def getMessage():
    json_string = request.get_data().decode('utf-8')
    update = telebot.types.Update.de_json(json_string)
    bot.process_new_updates([update])
    return "!", 200

@app.route("/")
def webhook():
    bot.remove_webhook()
    # Хелпер для автоматической привязки вебхука при заходе на главную страницу сайта
    url = 'https://' + request.host + '/' + TOKEN
    bot.set_webhook(url=url)
    return "Вебхук успешно настроен!", 200

# Шаг 1: Старт и запрос ФИО
@bot.message_handler(commands=['start'])
def send_welcome(message):
    chat_id = message.chat.id
    user_steps[chat_id] = {}
    bot.send_message(chat_id, "⚽ Привет! Давай оформим заявку на матч.\n\nВведите ваши **ФИО**:")
    bot.register_next_step_handler(message, get_fio)

def get_fio(message):
    chat_id = message.chat.id
    if chat_id not in user_steps: return
    user_steps[chat_id]['fio'] = message.text
    bot.send_message(chat_id, "Введите название **Первой команды**:")
    bot.register_next_step_handler(message, get_team1)

def get_team1(message):
    chat_id = message.chat.id
    if chat_id not in user_steps: return
    user_steps[chat_id]['team1'] = message.text
    bot.send_message(chat_id, "Введите название **Второй команды**:")
    bot.register_next_step_handler(message, get_team2)

def get_team2(message):
    chat_id = message.chat.id
    if chat_id not in user_steps: return
    user_steps[chat_id]['team2'] = message.text
    
    markup = types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True)
    btn_win = types.KeyboardButton("Победа")
    btn_draw = types.KeyboardButton("Ничья")
    btn_lose = types.KeyboardButton("Поражение")
    markup.add(btn_win, btn_draw, btn_lose)
    
    bot.send_message(chat_id, "Как сыграли? Выберите **исход матча** с помощью кнопок:", reply_markup=markup)
    bot.register_next_step_handler(message, get_outcome)

def get_outcome(message):
    chat_id = message.chat.id
    if chat_id not in user_steps: return
    
    outcome = message.text.strip()
    if outcome not in ["Победа", "Ничья", "Поражение"]:
        bot.send_message(chat_id, "❌ Пожалуйста, используйте кнопки для выбора исхода:")
        bot.register_next_step_handler(message, get_outcome)
        return
        
    user_steps[chat_id]['outcome'] = outcome
    markup_remove = types.ReplyKeyboardRemove()
    bot.send_message(
        chat_id, 
        "С каким точным счетом сыграли? (Введите цифры через дефис, например `2-1` или `0-0`):", 
        reply_markup=markup_remove
    )
    bot.register_next_step_handler(message, get_score)

def get_score(message):
    chat_id = message.chat.id
    if chat_id not in user_steps: return
    
    score_text = message.text.strip().replace(" ", "")
    if "-" not in score_text:
        bot.send_message(chat_id, "❌ Введите счет через дефис, например `1-1`:")
        bot.register_next_step_handler(message, get_score)
        return

    user_steps[chat_id]['score'] = score_text
    tg_user = message.from_user.username or message.from_user.first_name

    data = user_steps[chat_id]
    save_to_excel(tg_user, data['fio'], data['team1'], data['team2'], data['outcome'], data['score'])
    del user_steps[chat_id]

    bot.send_message(chat_id, "✅ Ваша заявка успешно принята и занесена в Excel таблицу!")

@bot.message_handler(commands=['get_excel'])
def send_excel(message):
    if os.path.exists(EXCEL_FILE):
        with open(EXCEL_FILE, 'rb') as f:
            bot.send_document(message.chat.id, f)
    else:
        bot.reply_to(message, "Таблица пуста.")

if __name__ == '__main__':
    # Локальный запуск (на сервере Render запускается через gunicorn)
    app.run(host="0.0.0.0", port=int(os.environ.get('PORT', 5000)))