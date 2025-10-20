import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from datetime import datetime, timedelta

# Налаштування логування
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Зберігання черги (формат: {date: [bookings]})
shower_queue = {
    'today': [],
    'tomorrow': []
}
time_slots = {
    'today': {},
    'tomorrow': {}
}

# Вечірні часові слоти (18:00 - 23:30)
AVAILABLE_SLOTS = [
    "18:00", "18:30", "19:00", "19:30", "20:00", "20:30",
    "21:00", "21:30", "22:00", "22:30", "23:00", "23:30"
]

def get_main_keyboard():
    """Головна клавіатура з кнопками"""
    keyboard = [
        [KeyboardButton("🚿 Забронювати душ")],
        [KeyboardButton("👀 Подивитись чергу")],
        [KeyboardButton("🚪 Скасувати бронювання"), KeyboardButton("ℹ️ Інформація")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Вітальне повідомлення з кнопками"""
    await update.message.reply_text(
        "🚿 **Вітаю у боті бронювання душу!**\n\n"
        "**Функціонал бота:**\n"
        "🕒 Бронювання на сьогодні та завтра (18:00-23:30)\n"
        "⏱️ Вибір тривалості: 30 хв або 1 година\n"
        "🔔 Сповіщення за 30 хв до вашого часу\n"
        "📢 Повідомлення про зміни в черзі\n"
        "💡 Оповіщення про вільні слоти\n"
        "📋 Перегляд черги на сьогодні/завтра\n"
        "❌ Скасування бронювання\n\n"
        "Натисніть \"ℹ️ Інформація\" для детальної довідки.\n\n"
        "Оберіть дію за допомогою кнопок нижче:",
        parse_mode='Markdown',
        reply_markup=get_main_keyboard()
    )

async def show_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показати детальну інформацію"""
    info_text = (
        "ℹ️ **ІНФОРМАЦІЯ ПРО БОТ**\n\n"
        "**📅 Бронювання:**\n"
        "• Можна бронювати на СЬОГОДНІ та ЗАВТРА\n"
        "• Доступний час: 18:00 - 23:30\n"
        "• Інтервали по 30 хвилин\n\n"
        "**⏱️ Тривалість:**\n"
        "• 30 хвилин (1 слот) - швидкий душ\n"
        "• 1 година (2 слоти) - максимальний час\n\n"
        "**🔔 Сповіщення:**\n"
        "• За 30 хвилин до вашого часу бот надішле нагадування\n"
        "• Якщо хтось скасує бронювання - ви дізнаєтесь про вільний слот\n"
        "• Якщо змінився порядок черги - отримаєте повідомлення\n"
        "• Не пропустіть свою чергу!\n\n"
        "**👥 Правила:**\n"
        "• Один користувач - одне бронювання на день\n"
        "• Можна скасувати і перебронювати\n"
        "• Будьте ввічливі до інших! 😊\n\n"
        "**Команди:**\n"
        "🚿 Забронювати душ - нове бронювання\n"
        "👀 Подивитись чергу - хто коли записаний\n"
        "🚪 Скасувати бронювання - видалити свій запис"
    )
    await update.message.reply_text(
        info_text,
        parse_mode='Markdown',
        reply_markup=get_main_keyboard()
    )

async def book_shower(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Вибір дня для бронювання"""
    user_id = update.effective_user.id
    
    # Перевірка чи користувач вже має бронювання
    has_today = any(person['id'] == user_id for person in shower_queue['today'])
    has_tomorrow = any(person['id'] == user_id for person in shower_queue['tomorrow'])
    
    # Створення inline клавіатури для вибору дня
    keyboard = []
    
    today = datetime.now().strftime("%d.%m.%Y")
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%d.%m.%Y")
    
    if not has_today:
        keyboard.append([InlineKeyboardButton(f"📅 Сьогодні ({today})", callback_data="day_today")])
    
    if not has_tomorrow:
        keyboard.append([InlineKeyboardButton(f"📅 Завтра ({tomorrow})", callback_data="day_tomorrow")])
    
    if not keyboard:
        await update.message.reply_text(
            "❌ У вас вже є бронювання на обидва дні!\n"
            "Спочатку скасуйте одне з них.",
            reply_markup=get_main_keyboard()
        )
        return
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "🚿 **Бронювання душу**\n\n"
        "Оберіть день:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def show_duration_options(query, day):
    """Показати варіанти тривалості"""
    keyboard = [
        [InlineKeyboardButton("⏱️ 30 хвилин (1 слот)", callback_data=f"duration_{day}_30")],
        [InlineKeyboardButton("⏱️ 1 година (2 слоти)", callback_data=f"duration_{day}_60")],
        [InlineKeyboardButton("« Назад", callback_data="back_to_day")]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    day_text = "сьогодні" if day == "today" else "завтра"
    date = datetime.now() if day == "today" else datetime.now() + timedelta(days=1)
    date_str = date.strftime("%d.%m.%Y")
    
    await query.edit_message_text(
        f"🚿 **Бронювання на {day_text}** ({date_str})\n\n"
        "Оберіть скільки часу вам потрібно:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

def get_available_slots_for_duration(day, duration_minutes):
    """Отримати доступні слоти для обраної тривалості"""
    available = []
    
    if duration_minutes == 30:
        # Для 30 хв - один слот
        for slot in AVAILABLE_SLOTS:
            if slot not in time_slots[day].values():
                available.append(slot)
    else:  # 60 хвилин
        # Для 1 години потрібно два послідовних вільних слота
        for i in range(len(AVAILABLE_SLOTS) - 1):
            slot1 = AVAILABLE_SLOTS[i]
            slot2 = AVAILABLE_SLOTS[i + 1]
            
            if slot1 not in time_slots[day].values() and slot2 not in time_slots[day].values():
                available.append(f"{slot1}")
    
    return available

async def show_time_slots(query, day, duration_minutes):
    """Показати доступні часові слоти"""
    available = get_available_slots_for_duration(day, duration_minutes)
    
    if not available:
        await query.edit_message_text(
            "❌ На жаль, немає вільних слотів на обрану тривалість.\n"
            "Спробуйте іншу тривалість або день."
        )
        return
    
    # Створення inline клавіатури з доступними слотами
    keyboard = []
    row = []
    for i, slot in enumerate(available):
        row.append(InlineKeyboardButton(f"✅ {slot}", callback_data=f"book_{day}_{duration_minutes}_{slot}"))
        if (i + 1) % 3 == 0:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    
    keyboard.append([InlineKeyboardButton("« Назад", callback_data=f"back_to_duration_{day}")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    duration_text = "30 хвилин" if duration_minutes == 30 else "1 година"
    day_text = "сьогодні" if day == "today" else "завтра"
    date = datetime.now() if day == "today" else datetime.now() + timedelta(days=1)
    date_str = date.strftime("%d.%m.%Y")
    
    await query.edit_message_text(
        f"🕒 **Доступні слоти на {day_text}** ({date_str})\n"
        f"Тривалість: {duration_text}\n\n"
        "Оберіть зручний для вас час:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обробка натискань inline кнопок"""
    query = update.callback_query
    
    try:
        await query.answer()
    except Exception as e:
        logger.error(f"Помилка при відповіді на callback: {e}")
    
    data = query.data
    
    # Перегляд черги
    if data == "view_today":
        await view_queue_for_day(query, "today")
        return
    elif data == "view_tomorrow":
        await view_queue_for_day(query, "tomorrow")
        return
    
    # Вибір дня
    if data.startswith("day_"):
        day = data.split("_")[1]
        await show_duration_options(query, day)
    
    # Повернення до вибору дня
    elif data == "back_to_day":
        user_id = query.from_user.id
        has_today = any(person['id'] == user_id for person in shower_queue['today'])
        has_tomorrow = any(person['id'] == user_id for person in shower_queue['tomorrow'])
        
        keyboard = []
        today = datetime.now().strftime("%d.%m.%Y")
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%d.%m.%Y")
        
        if not has_today:
            keyboard.append([InlineKeyboardButton(f"📅 Сьогодні ({today})", callback_data="day_today")])
        if not has_tomorrow:
            keyboard.append([InlineKeyboardButton(f"📅 Завтра ({tomorrow})", callback_data="day_tomorrow")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(
            "🚿 **Бронювання душу**\n\nОберіть день:",
            parse_mode='Markdown',
            reply_markup=reply_markup
        )
    
    # Вибір тривалості
    elif data.startswith("duration_"):
        parts = data.split("_")
        day = parts[1]
        duration = int(parts[2])
        await show_time_slots(query, day, duration)
    
    # Повернення до вибору тривалості
    elif data.startswith("back_to_duration_"):
        day = data.split("_")[3]
        await show_duration_options(query, day)
    
    # Бронювання конкретного часу
    elif data.startswith("book_"):
        parts = data.split("_")
        day = parts[1]
        duration_minutes = int(parts[2])
        start_time = parts[3]
        
        user = query.from_user
        user_id = user.id
        username = user.first_name or user.username or f"Користувач{user_id}"
        
        # Перевірка чи користувач вже має бронювання на цей день
        if any(person['id'] == user_id for person in shower_queue[day]):
            await query.edit_message_text("❌ У вас вже є бронювання на цей день!")
            return
        
        # Визначення слотів
        slots = [start_time]
        if duration_minutes == 60:
            start_index = AVAILABLE_SLOTS.index(start_time)
            if start_index + 1 < len(AVAILABLE_SLOTS):
                slots.append(AVAILABLE_SLOTS[start_index + 1])
        
        # Перевірка чи слоти вільні
        for slot in slots:
            if slot in time_slots[day].values():
                await query.edit_message_text("❌ Цей час вже зайнятий!")
                return
        
        # Додавання бронювання
        end_time = slots[-1]
        
        # Зберегти стару чергу для порівняння
        old_queue_order = get_queue_order(day)
        
        shower_queue[day].append({
            'id': user_id,
            'name': username,
            'start_time': start_time,
            'end_time': end_time,
            'duration': duration_minutes,
            'slots': slots,
            'booked_at': datetime.now()
        })
        
        # Зайняття слотів
        for slot in slots:
            time_slots[day][f"{user_id}_{slot}"] = slot
        
        # Перевірити зміни в черзі
        new_queue_order = get_queue_order(day)
        await notify_queue_changes(context, old_queue_order, new_queue_order, user_id, day)
        
        # Розрахунок часу закінчення
        hour, minute = map(int, end_time.split(":"))
        minute += 30
        if minute >= 60:
            hour += 1
            minute -= 60
        end_time_str = f"{hour:02d}:{minute:02d}"
        
        duration_text = "30 хвилин" if duration_minutes == 30 else "1 година"
        day_text = "сьогодні" if day == "today" else "завтра"
        date = datetime.now() if day == "today" else datetime.now() + timedelta(days=1)
        date_str = date.strftime("%d.%m.%Y")
        
        # Запланувати сповіщення
        schedule_notification(context, user_id, start_time, date_str, day)
        
        await query.edit_message_text(
            f"✅ **Бронювання підтверджено!**\n\n"
            f"👤 {username}\n"
            f"📅 Дата: {day_text} ({date_str})\n"
            f"🕒 Час: {start_time} - {end_time_str}\n"
            f"⏱️ Тривалість: {duration_text}\n\n"
            f"🔔 Ви отримаєте нагадування за 30 хвилин до початку!",
            parse_mode='Markdown'
        )

def schedule_notification(context, user_id, start_time, date, day):
    """Запланувати сповіщення за 30 хв до початку"""
    if not context.job_queue:
        logger.warning("Job queue не ініціалізована, сповіщення не буде заплановано")
        return
    
    # Розрахунок часу сповіщення
    target_date = datetime.now() if day == "today" else datetime.now() + timedelta(days=1)
    hour, minute = map(int, start_time.split(":"))
    
    notification_time = target_date.replace(hour=hour, minute=minute, second=0, microsecond=0) - timedelta(minutes=30)
    
    # Якщо час сповіщення вже минув, не плануємо
    if notification_time > datetime.now():
        delay = (notification_time - datetime.now()).total_seconds()
        context.application.job_queue.run_once(
            send_notification,
            delay,
            data={'user_id': user_id, 'start_time': start_time, 'date': date},
            name=f"notification_{user_id}_{day}"
        )

async def send_notification(context: ContextTypes.DEFAULT_TYPE):
    """Надіслати сповіщення користувачу"""
    job_data = context.job.data
    user_id = job_data['user_id']
    start_time = job_data['start_time']
    date = job_data['date']
    
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=f"🔔 **НАГАДУВАННЯ!**\n\n"
                 f"Ваша черга на душ через 30 хвилин!\n"
                 f"📅 {date}\n"
                 f"🕒 {start_time}\n\n"
                 f"Будьте готові! 🚿",
            parse_mode='Markdown'
        )
    except Exception as e:
        logger.error(f"Помилка надсилання сповіщення: {e}")

async def cancel_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Скасувати бронювання користувача"""
    user_id = update.effective_user.id
    
    # Знайти бронювання користувача
    found_day = None
    cancelled_slots = []
    cancelled_time = None
    
    for day in ['today', 'tomorrow']:
        for i, person in enumerate(shower_queue[day]):
            if person['id'] == user_id:
                found_day = day
                cancelled_slots = person['slots'].copy()
                cancelled_time = person['start_time']
                
                # Видалити зайняті слоти
                for slot in person['slots']:
                    key = f"{user_id}_{slot}"
                    if key in time_slots[day]:
                        del time_slots[day][key]
                
                # Скасувати сповіщення
                if context.job_queue:
                    current_jobs = context.job_queue.get_jobs_by_name(f"notification_{user_id}_{day}")
                    for job in current_jobs:
                        job.schedule_removal()
                
                shower_queue[day].pop(i)
                break
        
        if found_day:
            break
    
    if found_day:
        day_text = "сьогодні" if found_day == "today" else "завтра"
        await update.message.reply_text(
            f"✅ Ваше бронювання на {day_text} скасовано!",
            reply_markup=get_main_keyboard()
        )
        
        # Сповістити інших користувачів про вільний слот
        if cancelled_slots and cancelled_time:
            await notify_slot_available(context, cancelled_slots, cancelled_time, found_day)
    else:
        await update.message.reply_text(
            "❌ У вас немає активного бронювання!",
            reply_markup=get_main_keyboard()
        )

async def notify_slot_available(context: ContextTypes.DEFAULT_TYPE, slots, start_time, day):
    """Сповістити користувачів про звільнений слот"""
    date = datetime.now() if day == "today" else datetime.now() + timedelta(days=1)
    date_str = date.strftime("%d.%m.%Y")
    day_text = "сьогодні" if day == "today" else "завтра"
    
    # Сповістити всіх користувачів у черзі на цей день
    for person in shower_queue[day]:
        try:
            slot_text = f"{start_time}"
            if len(slots) > 1:
                slot_text += f" (1 година)"
            else:
                slot_text += f" (30 хв)"
            
            await context.bot.send_message(
                chat_id=person['id'],
                text=f"📢 **Увага!**\n\n"
                     f"Звільнився час на {day_text}: {slot_text}\n"
                     f"📅 {date_str}\n\n"
                     f"Ви можете перебронювати, якщо цей час вам зручніший!",
                parse_mode='Markdown'
            )
        except Exception as e:
            logger.error(f"Помилка надсилання сповіщення про вільний слот: {e}")

def get_queue_order(day):
    """Отримати порядок черги відсортований за часом"""
    sorted_queue = sorted(shower_queue[day], key=lambda x: x['start_time'])
    return [(person['id'], person['start_time']) for person in sorted_queue]

async def notify_queue_changes(context: ContextTypes.DEFAULT_TYPE, old_order, new_order, new_user_id, day):
    """Сповістити користувачів про зміни в черзі"""
    if not old_order:
        return
    
    old_positions = {user_id: idx for idx, (user_id, _) in enumerate(old_order)}
    new_positions = {user_id: idx for idx, (user_id, _) in enumerate(new_order)}
    
    date = datetime.now() if day == "today" else datetime.now() + timedelta(days=1)
    date_str = date.strftime("%d.%m.%Y")
    day_text = "сьогодні" if day == "today" else "завтра"
    
    for user_id, time in new_order:
        if user_id == new_user_id:
            continue
        
        old_pos = old_positions.get(user_id)
        new_pos = new_positions.get(user_id)
        
        if old_pos is not None and new_pos is not None and new_pos != old_pos:
            try:
                user_time = None
                for person in shower_queue[day]:
                    if person['id'] == user_id:
                        user_time = person['start_time']
                        break
                
                if new_pos > old_pos:
                    await context.bot.send_message(
                        chat_id=user_id,
                        text=f"📢 **Зміна в черзі на {day_text}!**\n\n"
                             f"Хтось забронював раніший час.\n"
                             f"Ваша позиція: #{new_pos + 1}\n"
                             f"Ваш час залишається: {user_time}\n"
                             f"📅 {date_str}",
                        parse_mode='Markdown'
                    )
                else:
                    await context.bot.send_message(
                        chat_id=user_id,
                        text=f"✨ **Гарні новини!**\n\n"
                             f"Ви стали раніше в черзі на {day_text}!\n"
                             f"Нова позиція: #{new_pos + 1}\n"
                             f"Ваш час: {user_time}\n"
                             f"📅 {date_str}",
                        parse_mode='Markdown'
                    )
            except Exception as e:
                logger.error(f"Помилка надсилання сповіщення про зміну черги: {e}")

async def show_queue(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Вибір дня для перегляду черги"""
    keyboard = [
        [InlineKeyboardButton("📅 Сьогодні", callback_data="view_today")],
        [InlineKeyboardButton("📅 Завтра", callback_data="view_tomorrow")]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "👀 **Перегляд черги**\n\n"
        "Оберіть день:",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )

async def view_queue_for_day(query, day):
    """Показати чергу на обраний день"""
    if not shower_queue[day]:
        day_text = "сьогодні" if day == "today" else "завтра"
        date = datetime.now() if day == "today" else datetime.now() + timedelta(days=1)
        date_str = date.strftime("%d.%m.%Y")
        
        await query.edit_message_text(
            f"Черга на {day_text} ({date_str}) порожня! 🎉\n"
            "Ви можете забронювати будь-який час!"
        )
        return
    
    # Сортування за часом
    sorted_queue = sorted(shower_queue[day], key=lambda x: x['start_time'])
    
    date = datetime.now() if day == "today" else datetime.now() + timedelta(days=1)
    date_str = date.strftime("%d.%m.%Y")
    day_text = "сьогодні" if day == "today" else "завтра"
    
    queue_text = f"🚿 **Черга на душ: {day_text}**\n📅 {date_str}\n\n"
    
    for i, person in enumerate(sorted_queue, 1):
        duration_text = "30 хв" if person['duration'] == 30 else "1 год"
        
        # Розрахунок часу закінчення
        end_time = person['end_time']
        hour, minute = map(int, end_time.split(":"))
        minute += 30
        if minute >= 60:
            hour += 1
            minute -= 60
        end_time_str = f"{hour:02d}:{minute:02d}"
        
        queue_text += f"{i}. **{person['name']}**\n"
        queue_text += f"   🕒 {person['start_time']} - {end_time_str} ({duration_text})\n\n"
    
    await query.edit_message_text(
        queue_text,
        parse_mode='Markdown'
    )

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обробка текстових повідомлень (натискань кнопок)"""
    text = update.message.text
    
    if text == "🚿 Забронювати душ":
        await book_shower(update, context)
    elif text == "👀 Подивитись чергу":
        await show_queue(update, context)
    elif text == "🚪 Скасувати бронювання":
        await cancel_booking(update, context)
    elif text == "ℹ️ Інформація":
        await show_info(update, context)
    else:
        await update.message.reply_text(
            "Оберіть дію за допомогою кнопок нижче:",
            reply_markup=get_main_keyboard()
        )

def main():
    """Запустити бота"""
    TOKEN = "8376320667:AAE74S2sxB8ntF36TqyGIYCaJUc2nCFxAYQ"
    
    logger.info("Ініціалізація бота...")
    
    application = (
        Application.builder()
        .token(TOKEN)
        .build()
    )
    
    # Реєстрація обробників
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    
    # Запустити бота
    logger.info("Бот запущено і чекає на повідомлення...")
    print("✅ Бот запущено успішно!")
    print("Функціонал:")
    print("  • Бронювання на сьогодні та завтра")
    print("  • Вибір тривалості: 30 хв або 1 година")
    print("  • Сповіщення за 30 хв до часу")
    print("  • Повідомлення про зміни в черзі")
    print("  • Оповіщення про вільні слоти")
    print("Натисніть Ctrl+C щоб зупинити бота")
    print("-" * 50)
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
