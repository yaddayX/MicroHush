import telebot 
from telebot import types
from catalog import CATEGORIES, PRODUCTS_BUY, PRODUCTS_RENT
import json
import copy
import logging
import os
from dotenv import load_dotenv

load_dotenv()
API_TOKEN = os.getenv('TELEGRAM_TOKEN')
bot = telebot.TeleBot(API_TOKEN)

admin_chat_id = '7136253553'

user_agreement = 'https://telegra.ph/Polzovatelskoe-soglashenie-servisa-Nevidimka-08-26'

# Функция открывает файл с базой данных в режиме чтения и сохраняет его
def load_users():
    try:
        with open('db.json', 'r', encoding='utf-8') as file:
            return json.load(file)
    except FileNotFoundError:
        return {}

# Функция открывает файл с базой данных в режиме записи. Записывает данные в файл.
def save_users(users):
    with open('db.json', 'w', encoding='utf-8') as file:
        json.dump(users, file, ensure_ascii=False, indent=4)

users = load_users()

# Дебаг с регистрацией админа
admin_id = str(admin_chat_id)
if admin_id not in users:
    users[admin_id] = {
        'name': 'Администратор',
        'username': 'admin',
        'id': int(admin_id),
        'in_support_mode': False,
        'status': 'admin', 
        'successful_deals': 0,
        'order_type': None
    }
    save_users(users)

# Функция, которая в начале берет значения в user_id (айди пользователя). Далее, если пользователь с таким айди найден,
# ему присваивается статус pending - режим ожидания в заявке. Далее вызывается save_users (которая записывает данные в файл)
def set_status_pending(user_id):
    user = users.get(str(user_id))
    if user:
        user['status'] = 'pending'
        save_users(users)
        logging.info(f'User {user_id} status updated to PENDING.')
    else:
        logging.warning(f'User {user_id} not found in database.')

# Клавиатуры

reply_keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
reply_keyboard.row("🌟 Заказать аренду", "💳 Покупка комплекта")
reply_keyboard.row("🎙 Написать в поддержку")

admin_keyboard = copy.deepcopy(reply_keyboard)
admin_keyboard.add(types.KeyboardButton("💻 Список заявок"))

# Старт и регистрация нового пользователя

def send_welcome(message):
    chat_id = message.chat.id
    if str(chat_id) == admin_chat_id:
        bot.send_message(chat_id, "Добро пожаловать, администратор!", reply_markup=admin_keyboard)
    else:
        bot.send_message(chat_id, "Добро пожаловать в сервис аренды микронаушников! Как к Вам обращаться?")
        bot.register_next_step_handler(message, save_name_and_go)

@bot.message_handler(commands=['start'])
def send_user_agreement(message):
    markup = telebot.types.InlineKeyboardMarkup()
    button_agree = telebot.types.InlineKeyboardButton(text='✅Соглашаюсь', callback_data='agree')
    markup.add(button_agree)

    agreement_link = user_agreement

    bot.send_message(
        message.chat.id,
        f'Добро пожаловать! Для начала, необходимо ознакомиться и согласиться с нашим [Пользовательским соглашением]({agreement_link})',
        parse_mode='Markdown',
        disable_web_page_preview=True,
        reply_markup=markup
    )

@bot.callback_query_handler(func=lambda call: call.data == 'agree')
def agree_button_user(call):
    chat_id = call.message.chat.id

    bot.send_message(admin_chat_id, f'Новый пользователь принял условия соглашения!')

    bot.edit_message_text(chat_id=chat_id, message_id=call.message.message_id, text=f'Вы успешно приняли условия пользовательского соглашения!')

    send_welcome(call.message)

def send_welcome(message):
    chat_id = message.chat.id
    if str(chat_id) == admin_chat_id:
        bot.send_message(chat_id, "Добро пожаловать, администратор!", reply_markup=admin_keyboard)
    else:
        bot.send_message(chat_id, "Добро пожаловать в сервис аренды микронаушников! Как к Вам обращаться?")
        bot.register_next_step_handler(message, save_name_and_go)

# Функция, которая сохраняет имя пользователя и формирует данные, которые будут храниться в базе данных
def save_name_and_go(message):
    chat_id = str(message.chat.id)
    username = message.from_user.username or ''
    name = message.text.strip()

    users[chat_id] = {
        'name': name,
        'username': username,
        'id': int(chat_id),
        'in_support_mode': False,
        'status': 'pending',
        'successful_deals': 0
        }
    
    save_users(users)

    bot.send_message(int(chat_id), f"Отлично, {name}! Теперь Вы можете пользоваться нашим сервисом:", reply_markup=reply_keyboard)

# Обработка кнопок главного меню 
@bot.message_handler(func=lambda m: True)
def handle_reply_buttons(message):
    chat_id = message.chat.id
    if message.text == "🌟 Заказать аренду":
        # Сохранение выбора клиента
        users[str(chat_id)]['order_type'] = 'rent'
        save_users(users)
        show_categories(message, 'rent')
    elif message.text == "💳 Покупка комплекта":
        users[str(chat_id)]['order_type'] = 'buy'
        save_users(users)
        show_categories(message, 'buy')
    elif message.text == "🎙 Написать в поддержку":
        handle_support_request(message)
    elif message.text == "💻 Список заявок" and str(chat_id) == admin_chat_id:
        aplication_list(message)

# Показываем категории в зависимости от типа заказа
def show_categories(message, order_type):
    kb = types.InlineKeyboardMarkup()
    for cat_key, cat_name in CATEGORIES.items():
        kb.add(types.InlineKeyboardButton(cat_name, callback_data=f'category_{order_type}_{cat_key}'))
    bot.send_message(message.chat.id, 'Выберите категорию микронаушников:', reply_markup=kb)

# Обработка выбора категории
@bot.callback_query_handler(func=lambda call: call.data.startswith('category_'))
def category_selected(call):
    _, order_type, category_key = call.data.split('_', 2)

    # Получение словаря товаров
    products = PRODUCTS_RENT if order_type == 'rent' else PRODUCTS_BUY

    # Фильтруем модели по категории
    models = [(p['title'], key) for key, p in products.items() if p['category'] == category_key]

    if not models:
        bot.answer_callback_query(call.id, 'Товары в этой категории отсутствуют.')
        return

    kb = types.InlineKeyboardMarkup()
    for model_title, model_key in models:
        kb.add(types.InlineKeyboardButton(model_title, callback_data=f'product_{order_type}_{model_key}'))

    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=f'Выберите модель из категории: "{CATEGORIES[category_key]}":',
        reply_markup=kb
    )

# Показ карточки товара
@bot.callback_query_handler(func=lambda call: call.data.startswith('product_'))
def show_product(call):
    _, order_type, product_key = call.data.split('_', 2)

    products = PRODUCTS_RENT if order_type == 'rent' else PRODUCTS_BUY

    product = products.get(product_key)
    if not product:
        bot.answer_callback_query(call.id, 'Товар не найден.')
        return

    card_text = f"<b>{product['title']}</b>\n\n{product['description']}\nЦена: {product['price']}"
    kb = types.InlineKeyboardMarkup()
    # Передаем в заявку order_type, чтобы знать аренда или покупка
    kb.add(types.InlineKeyboardButton('Оформить заявку', callback_data=f'offer_{order_type}_{product_key}'))

    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=card_text,
        parse_mode='HTML',
        reply_markup=kb
    )

# Оформление заявки
@bot.callback_query_handler(func=lambda call: call.data.startswith('offer_'))
def offer_product(call):
    _, order_type, product_key = call.data.split('_', 2)

    products = PRODUCTS_RENT if order_type == 'rent' else PRODUCTS_BUY
    product = products.get(product_key)

    if not product:
        bot.answer_callback_query(call.id, 'Товар не найден.')
        return

    kb = types.InlineKeyboardMarkup()
    kb.add(
        types.InlineKeyboardButton('Да', callback_data=f'confirm_yes_{order_type}_{product_key}'),
        types.InlineKeyboardButton('Нет', callback_data=f'confirm_no_{order_type}_{product_key}')
    )

    bot.send_message(call.message.chat.id, f'Вы уверены, что хотите отправить заявку на {product["title"]}?', reply_markup=kb)

# Подтверждение заявки 
@bot.callback_query_handler(func=lambda call: call.data.startswith('confirm_'))
def handle_confirm(call):
    parts = call.data.split('_', 3)
    action = parts[1]
    order_type = parts[2]
    product_key = parts[3]

    products = PRODUCTS_RENT if order_type == 'rent' else PRODUCTS_BUY
    product = products.get(product_key)

    if not product:
        bot.answer_callback_query(call.id, 'Товар не найден.')
        return

    if action == 'yes':
        set_status_pending(call.from_user.id)
        bot.send_message(call.message.chat.id, f'Вы успешно отправили заявку на {product["title"]} ({ "аренда" if order_type=="rent" else "покупка" })!')
        user_username = call.from_user.username or "без username"
        admin_message = f'Пользователь @{user_username} отправил заявку на {product["title"]} ({order_type})'
        bot.send_message(admin_chat_id, admin_message)
    else:
        bot.send_message(call.message.chat.id, 'Вы отменили заявку!')

# Админские функции
@bot.message_handler(func=lambda message: message.text == '💻 Список заявок' and str(message.chat.id) == admin_chat_id)
def aplication_list(message):
    pending_users = [user for user in users.values() if user['status'] == 'pending']
    if not pending_users:
        bot.send_message(message.chat.id, 'Нет заявок в ожидании.')
        return
    kb = types.InlineKeyboardMarkup()
    for user in pending_users:
        kb.add(types.InlineKeyboardButton(user['name'], callback_data=f'app_{user["id"]}'))
    bot.send_message(message.chat.id, 'Список входящих заявок:', reply_markup=kb)

@bot.callback_query_handler(func=lambda call: call.data.startswith('app_'))
def aplication_detail(call):
    user_id = call.data.split('_')[1]
    user = next((u for u in users.values() if str(u['id']) == user_id), None)
    if user:
        kb = types.InlineKeyboardMarkup()
        kb.add(
            types.InlineKeyboardButton('Успешно', callback_data=f'success_{user_id}'),
            types.InlineKeyboardButton('Отклонить', callback_data=f'no_{user_id}')
        )
        bot.send_message(call.message.chat.id, f'{user["name"]} (@{user["username"]}) ждет одобрения', reply_markup=kb)
    else:
        bot.answer_callback_query(call.id, 'Пользователь не найден')

@bot.callback_query_handler(func=lambda call: call.data.startswith('success_'))
def mark_as_success(call):
    user_id = call.data.split('_')[1]
    user = next((u for u in users.values() if str(u['id']) == user_id), None)
    if user:
        user['status'] = 'completed'
        user['successful_deals'] += 1
        save_users(users)
        bot.answer_callback_query(call.id, 'Сделка успешно завершена')

@bot.callback_query_handler(func=lambda call: call.data.startswith('no_'))
def mark_as_no(call):
    user_id = call.data.split('_')[1]
    user = next((u for u in users.values() if str(u['id']) == user_id), None)
    if user:
        user['status'] = 'no'
        save_users(users)
        bot.answer_callback_query(call.id, 'Заявка отклонена')

# Поддержка 
def handle_support_request(message):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add('Отмена')
    bot.send_message(message.chat.id, 'Напишите обращение в поддержку. Мы ответим в течение 5 минут!', reply_markup=kb)
    bot.register_next_step_handler(message, process_support_message)

def process_support_message(message):
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton('Ответить', callback_data=f'reply_admin_{message.chat.id}'))
    if message.text == 'Отмена':
        bot.send_message(message.chat.id, 'Вы отменили обращение в поддержку.', reply_markup=reply_keyboard)
        return
    
    # Валидация медиафайлов
    if message.text:
        bot.send_message(admin_chat_id, f'Новое сообщение от @{message.from_user.username}:\n{message.text}', reply_markup=kb)
        bot.send_message(message.chat.id, 'Спасибо за обращение! Мы свяжемся с Вами в течение 5 минут!', reply_markup=reply_keyboard)

    elif message.photo:
        file_id = message.photo[-1].file_id
        caption = message.caption or ''
        bot.send_photo(admin_chat_id, file_id, caption=f'Новое сообщение от @{message.from_user.username}:\n{caption}', reply_markup=kb)
        bot.send_message(message.chat.id, 'Спасибо за обращение! Мы свяжемся с Вами в течение 5 минут!', reply_markup=reply_keyboard)
    
    elif message.video:
        file_id = message.video.file_id
        caption = message.caption or ''
        bot.send_video(admin_chat_id, file_id, caption=f'Новое сообщение от @{message.from_user.username}:\n{caption}', reply_markup=kb)
        bot.send_message(message.chat.id, 'Спасибо за обращение! Мы свяжемся с Вами в течение 5 минут!', reply_markup=reply_keyboard)

    else:
        bot.send_message(message.chat.id, 'Извините, я пока что поддержимаю только текст или медиафайлы', reply_markup=reply_keyboard)
        return

@bot.callback_query_handler(func=lambda call: call.data.startswith('reply_admin_'))
def handle_reply(call):
    user_id = call.data.split('_')[2]
    username = bot.get_chat(user_id).username
    bot.send_message(call.message.chat.id, f'Введите сообщение для пользователя @{username}: ')
    bot.register_next_step_handler(call.message, send_reply, user_id=user_id)

def send_reply(messaage, user_id):
    bot.send_message(int(user_id), f'Ответ от службы поддержки:\n{messaage.text}')
    bot.send_message(admin_chat_id, 'Ваше сообщение отправлено клиенту!')

if __name__ == '__main__':
    print("Бот запущен!")
    bot.infinity_polling()