import os
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
import json
import re
import html

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, 
    ParseMode, InputMediaPhoto, InputFile
)
from telegram.ext import (
    Updater, CommandHandler, MessageHandler, Filters,
    CallbackQueryHandler, CallbackContext, ConversationHandler,
    PicklePersistence
)

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler('moderation_system.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Конфигурация
BOT_TOKEN = "8508544328:AAEc-lYux_hf8pn1e-v0I9MS8Xh7MdWEzW0"
SYSTEM_NAME = "🏛️ Государственная система модерации контента Telegram"
SYSTEM_VERSION = "2.0"
OWNER_USERNAME = "@aurieza"

# Состояния для ConversationHandler
(
    MAIN_MENU, LINK, REASON, DESCRIPTION, CONFIRM,
    QUESTION, APPEAL, ADD_ADMIN, BAN_USER, ADMIN_SETTINGS
) = range(10)

# Пути к файлам данных
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

REPORTS_FILE = os.path.join(DATA_DIR, "reports.json")
ADMINS_FILE = os.path.join(DATA_DIR, "admins.json")
BANS_FILE = os.path.join(DATA_DIR, "bans.json")
QUESTIONS_FILE = os.path.join(DATA_DIR, "questions.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
STATS_FILE = os.path.join(DATA_DIR, "stats.json")

# Причины жалоб с улучшенным оформлением
REASONS = {
    "spam": {
        "text": "📨 Спам и навязчивая реклама",
        "description": "Рассылка нежелательной рекламы, флуд, массовые рассылки",
        "severity": "medium",
        "icon": "📨",
        "color": "#FFA500"
    },
    "violence": {
        "text": "⚔️ Насилие и угрозы",
        "description": "Пропаганда насилия, угрозы, призывы к причинению вреда",
        "severity": "high",
        "icon": "⚔️",
        "color": "#DC143C"
    },
    "pornography": {
        "text": "🔞 Порнография и контент 18+",
        "description": "Распространение порнографии, эротики, контента для взрослых",
        "severity": "high",
        "icon": "🔞",
        "color": "#8B0000"
    },
    "drugs": {
        "text": "💊 Пропаганда наркотиков",
        "description": "Реклама наркотиков, пропаганда употребления ПАВ",
        "severity": "critical",
        "icon": "💊",
        "color": "#800080"
    },
    "fraud": {
        "text": "🎭 Мошенничество и обман",
        "description": "Финансовые пирамиды, обман пользователей, скам-проекты",
        "severity": "high",
        "icon": "🎭",
        "color": "#FF4500"
    },
    "terrorism": {
        "text": "🚨 Терроризм и экстремизм",
        "description": "Пропаганда терроризма, экстремистские материалы",
        "severity": "critical",
        "icon": "🚨",
        "color": "#B22222"
    },
    "child_abuse": {
        "text": "👶 Жестокое обращение с детьми",
        "description": "Контент, связанный с эксплуатацией или вредом детям",
        "severity": "critical",
        "icon": "👶",
        "color": "#FF0000"
    },
    "illegal_goods": {
        "text": "🚫 Незаконные товары и услуги",
        "description": "Продажа запрещенных товаров, оружия, поддельных документов",
        "severity": "high",
        "icon": "🚫",
        "color": "#2F4F4F"
    },
    "copyright": {
        "text": "©️ Нарушение авторских прав",
        "description": "Незаконное распространение контента, пиратство",
        "severity": "medium",
        "icon": "©️",
        "color": "#1E90FF"
    },
    "personal_dislike": {
        "text": "👎 Не соответствует предпочтениям",
        "description": "Контент, не нарушающий законы, но неприятный пользователю",
        "severity": "low",
        "icon": "👎",
        "color": "#808080"
    },
    "remove_request": {
        "text": "🗑️ Требует удаления",
        "description": "Запрос на удаление контента, не нарушающего законодательство",
        "severity": "low",
        "icon": "🗑️",
        "color": "#A9A9A9"
    },
    "other": {
        "text": "📋 Иное нарушение",
        "description": "Другие виды нарушений, не указанные в списке",
        "severity": "medium",
        "icon": "📋",
        "color": "#696969"
    }
}

# Цвета для серьезности
SEVERITY_COLORS = {
    "critical": "🔴",
    "high": "🟠", 
    "medium": "🟡",
    "low": "🟢"
}

# Иконки для навигации
ICONS = {
    "home": "🏠",
    "back": "↩️",
    "forward": "↪️",
    "check": "✅",
    "cross": "❌",
    "warning": "⚠️",
    "info": "ℹ️",
    "question": "❓",
    "settings": "⚙️",
    "stats": "📊",
    "users": "👥",
    "shield": "🛡️",
    "ban": "🚫",
    "time": "⏰",
    "calendar": "📅",
    "document": "📄",
    "link": "🔗",
    "search": "🔍",
    "plus": "➕",
    "minus": "➖",
    "edit": "✏️",
    "trash": "🗑️",
    "send": "📨",
    "receive": "📬",
    "lock": "🔒",
    "unlock": "🔓",
    "star": "⭐",
    "crown": "👑"
}

# Роли администраторов
ROLES = {
    "owner": {
        "name": "Владелец системы",
        "icon": ICONS["crown"],
        "level": 100
    },
    "superadmin": {
        "name": "Главный администратор", 
        "icon": ICONS["star"],
        "level": 90
    },
    "admin": {
        "name": "Администратор",
        "icon": "👨‍💼",
        "level": 70
    },
    "moderator": {
        "name": "Модератор",
        "icon": "👮‍♂️",
        "level": 50
    },
    "support": {
        "name": "Техническая поддержка",
        "icon": "🛠️",
        "level": 30
    }
}

@dataclass
class UserReport:
    """Модель жалобы пользователя"""
    report_id: str
    user_id: int
    username: Optional[str]
    channel_link: str
    reason: str
    description: str
    status: str  # pending, in_progress, approved, rejected, archived
    severity: str
    priority: int
    created_at: str
    updated_at: str
    admin_id: Optional[int] = None
    admin_username: Optional[str] = None
    admin_action: Optional[str] = None
    admin_comment: Optional[str] = None
    action_date: Optional[str] = None
    appeal_status: Optional[str] = None
    attachments: List[str] = None

@dataclass
class Admin:
    """Модель администратора"""
    user_id: int
    username: Optional[str]
    role: str
    display_name: str
    added_by: Optional[int] = None
    added_at: str = None
    last_active: str = None
    is_active: bool = True
    permissions: List[str] = None
    stats: Dict = None

@dataclass
class Ban:
    """Модель блокировки пользователя"""
    ban_id: str
    user_id: int
    reason: str
    admin_id: int
    admin_role: str
    banned_at: str
    expires_at: Optional[str] = None
    is_permanent: bool = False
    appeal_status: Optional[str] = None
    appeal_reviewed_by: Optional[int] = None
    appeal_result: Optional[str] = None

@dataclass
class SystemStats:
    """Статистика системы"""
    total_reports: int = 0
    pending_reports: int = 0
    processed_reports: int = 0
    today_reports: int = 0
    total_admins: int = 0
    active_admins: int = 0
    total_bans: int = 0
    active_bans: int = 0
    uptime_days: int = 0
    avg_response_time: float = 0.0

class TelegramModerationSystem:
    """Основная система модерации"""
    
    def __init__(self):
        self.reports: Dict[str, UserReport] = {}
        self.admins: Dict[int, Admin] = {}
        self.bans: Dict[str, Ban] = {}
        self.questions: Dict[str, dict] = {}
        self.settings = self.load_settings()
        self.stats = SystemStats()
        self.load_all_data()
        self.initialize_system()
    
    def load_settings(self) -> Dict:
        """Загружаем настройки системы"""
        default_settings = {
            "system_name": SYSTEM_NAME,
            "owner_id": None,
            "owner_username": OWNER_USERNAME,
            "max_reports_per_user": 5,
            "response_time_hours": 24,
            "auto_archive_days": 30,
            "anonymous_mode": True,
            "notification_enabled": True,
            "auto_ban_threshold": 3,
            "welcome_message": self.get_welcome_message(),
            "rules": self.get_system_rules()
        }
        
        try:
            if os.path.exists(SETTINGS_FILE):
                with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                    loaded = json.load(f)
                    # Обновляем только существующие ключи
                    for key in default_settings:
                        if key in loaded:
                            default_settings[key] = loaded[key]
        except Exception as e:
            logger.error(f"Ошибка загрузки настроек: {e}")
        
        return default_settings
    
    def get_welcome_message(self) -> str:
        """Генерируем приветственное сообщение"""
        return f"""
{ICONS['shield']} *{SYSTEM_NAME}* v{SYSTEM_VERSION}

📜 *Официальная система обработки контент-жалоб*

🎯 *Назначение:* Прием и рассмотрение обращений о нарушающем 
законодательство РФ контенте в мессенджере Telegram.

⚖️ *Правовая основа:*
• Федеральный закон №149-ФЗ «Об информации»
• Федеральный закон №436-ФЗ «О защите детей»
• Кодекс Российской Федерации об административных правонарушениях

🛡️ *Принципы работы:*
1. Анонимность обращений
2. Коллегиальное рассмотрение
3. Соблюдение сроков
4. Профессионализм и объективность

📞 *Контакты поддержки:* {OWNER_USERNAME}
"""
    
    def get_system_rules(self) -> str:
        """Генерируем правила системы"""
        return f"""
📋 *ПРАВИЛА ИСПОЛЬЗОВАНИЯ СИСТЕМЫ*

1. *Достоверность информации:* Предоставляйте только проверенные данные
2. *Корректность формулировок:* Избегайте оскорблений и ненормативной лексики
3. *Конфиденциальность:* Не разглашайте детали рассмотрения третьим лицам
4. *Сроки рассмотрения:* Обычно 24-72 часа, критические случаи — ускоренно
5. *Обжалование:* Возможно в течение 7 дней после решения

⚠️ *Последствия нарушений:*
• Предупреждение
• Временная блокировка доступа
• Постоянная блокировка
• Передача данных в правоохранительные органы (в случае серьезных нарушений)

✅ *Соглашаясь с правилами, вы подтверждаете их понимание и принятие.*
"""
    
    def load_all_data(self):
        """Загружаем все данные системы"""
        # Загрузка жалоб
        try:
            if os.path.exists(REPORTS_FILE):
                with open(REPORTS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.reports = {rid: UserReport(**report) for rid, report in data.items()}
        except Exception as e:
            logger.error(f"Ошибка загрузки жалоб: {e}")
        
        # Загрузка администраторов
        try:
            if os.path.exists(ADMINS_FILE):
                with open(ADMINS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.admins = {int(aid): Admin(**admin) for aid, admin in data.items()}
        except Exception as e:
            logger.error(f"Ошибка загрузки администраторов: {e}")
        
        # Загрузка блокировок
        try:
            if os.path.exists(BANS_FILE):
                with open(BANS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.bans = {bid: Ban(**ban) for bid, ban in data.items()}
        except Exception as e:
            logger.error(f"Ошибка загрузки блокировок: {e}")
        
        # Загрузка статистики
        try:
            if os.path.exists(STATS_FILE):
                with open(STATS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.stats = SystemStats(**data)
        except Exception as e:
            logger.error(f"Ошибка загрузки статистики: {e}")
    
    def save_all_data(self):
        """Сохраняем все данные системы"""
        try:
            # Сохраняем настройки
            with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=2)
            
            # Сохраняем жалобы
            reports_data = {rid: asdict(report) for rid, report in self.reports.items()}
            with open(REPORTS_FILE, 'w', encoding='utf-8') as f:
                json.dump(reports_data, f, ensure_ascii=False, indent=2)
            
            # Сохраняем администраторов
            admins_data = {str(aid): asdict(admin) for aid, admin in self.admins.items()}
            with open(ADMINS_FILE, 'w', encoding='utf-8') as f:
                json.dump(admins_data, f, ensure_ascii=False, indent=2)
            
            # Сохраняем блокировки
            bans_data = {bid: asdict(ban) for bid, ban in self.bans.items()}
            with open(BANS_FILE, 'w', encoding='utf-8') as f:
                json.dump(bans_data, f, ensure_ascii=False, indent=2)
            
            # Сохраняем статистику
            with open(STATS_FILE, 'w', encoding='utf-8') as f:
                json.dump(asdict(self.stats), f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"Ошибка сохранения данных: {e}")
    
    def initialize_system(self):
        """Инициализация системы при первом запуске"""
        if not self.settings["owner_id"]:
            # Здесь нужно будет установить ID владельца
            logger.warning("Владелец системы не установлен!")
        
        # Обновляем статистику
        self.update_stats()
        
        # Создаем стандартного администратора если нужно
        if len(self.admins) == 0 and self.settings["owner_id"]:
            self.add_admin(
                user_id=self.settings["owner_id"],
                username=self.settings["owner_username"],
                role="owner",
                added_by=0,
                display_name="Владелец системы"
            )
    
    def update_stats(self):
        """Обновление статистики системы"""
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        
        self.stats.total_reports = len(self.reports)
        self.stats.pending_reports = len([r for r in self.reports.values() if r.status == "pending"])
        self.stats.processed_reports = self.stats.total_reports - self.stats.pending_reports
        self.stats.today_reports = len([r for r in self.reports.values() if r.created_at.startswith(today)])
        self.stats.total_admins = len(self.admins)
        self.stats.active_admins = len([a for a in self.admins.values() if a.is_active])
        self.stats.total_bans = len(self.bans)
        self.stats.active_bans = len([b for b in self.bans.values() if self.is_banned(b.user_id)])
        
        self.save_all_data()
    
    def create_report(self, user_id: int, username: str, channel_link: str, 
                     reason_key: str, description: str) -> UserReport:
        """Создаем новую жалобу"""
        report_id = f"REP-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        reason = REASONS.get(reason_key, REASONS["other"])
        severity = reason["severity"]
        
        # Определяем приоритет
        priority_map = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        priority = priority_map.get(severity, 2)
        
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        report = UserReport(
            report_id=report_id,
            user_id=user_id,
            username=username,
            channel_link=channel_link,
            reason=reason["text"],
            description=description,
            status="pending",
            severity=severity,
            priority=priority,
            created_at=now,
            updated_at=now,
            attachments=[]
        )
        
        self.reports[report_id] = report
        self.update_stats()
        self.notify_admins_about_report(report)
        
        return report
    
    def notify_admins_about_report(self, report: UserReport):
        """Уведомляем администраторов о новой жалобе"""
        # Реализация будет в основном коде бота
        logger.info(f"Новая жалоба: {report.report_id}")
    
    def is_banned(self, user_id: int) -> bool:
        """Проверяем, заблокирован ли пользователь"""
        for ban in self.bans.values():
            if ban.user_id == user_id:
                if ban.is_permanent:
                    return True
                
                if ban.expires_at:
                    expires = datetime.strptime(ban.expires_at, "%Y-%m-%d %H:%M:%S")
                    if datetime.now() > expires:
                        continue
                
                return True
        return False
    
    def add_admin(self, user_id: int, username: str, role: str, 
                 added_by: int, display_name: str) -> bool:
        """Добавляем администратора"""
        if user_id in self.admins:
            return False
        
        admin = Admin(
            user_id=user_id,
            username=username,
            role=role,
            display_name=display_name,
            added_by=added_by,
            added_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            last_active=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            is_active=True,
            permissions=self._get_role_permissions(role),
            stats={"processed_reports": 0, "bans_issued": 0, "response_time": 0.0}
        )
        
        self.admins[user_id] = admin
        self.update_stats()
        return True

# Инициализация системы
system = TelegramModerationSystem()

# Декораторы и вспомогательные функции
def format_text(text: str, parse_mode: str = ParseMode.MARKDOWN) -> str:
    """Форматирование текста"""
    return text

def create_keyboard(buttons: List[List[dict]], add_navigation: bool = False) -> InlineKeyboardMarkup:
    """Создание клавиатуры"""
    keyboard = []
    
    for row in buttons:
        keyboard_row = []
        for btn in row:
            if isinstance(btn, dict):
                keyboard_row.append(
                    InlineKeyboardButton(
                        text=btn.get("text", ""),
                        callback_data=btn.get("callback_data", "")
                    )
                )
        if keyboard_row:
            keyboard.append(keyboard_row)
    
    if add_navigation:
        keyboard.append([
            InlineKeyboardButton(f"{ICONS['home']} Главная", callback_data="main_menu"),
            InlineKeyboardButton(f"{ICONS['back']} Назад", callback_data="back")
        ])
    
    return InlineKeyboardMarkup(keyboard)

def send_rich_message(update: Update, text: str, keyboard=None, 
                     parse_mode: str = ParseMode.MARKDOWN, **kwargs):
    """Отправка форматированного сообщения"""
    if update.callback_query:
        if keyboard:
            update.callback_query.edit_message_text(
                text=format_text(text, parse_mode),
                reply_markup=keyboard,
                parse_mode=parse_mode,
                **kwargs
            )
        else:
            update.callback_query.edit_message_text(
                text=format_text(text, parse_mode),
                parse_mode=parse_mode,
                **kwargs
            )
    elif update.message:
        if keyboard:
            update.message.reply_text(
                text=format_text(text, parse_mode),
                reply_markup=keyboard,
                parse_mode=parse_mode,
                **kwargs
            )
        else:
            update.message.reply_text(
                text=format_text(text, parse_mode),
                parse_mode=parse_mode,
                **kwargs
            )

# Основные обработчики
def start_command(update: Update, context: CallbackContext) -> int:
    """Обработчик команды /start"""
    user = update.effective_user
    
    # Проверяем блокировку
    if system.is_banned(user.id):
        ban_message = f"""
{ICONS['ban']} *ДОСТУП ЗАБЛОКИРОВАН*

🔒 Ваш аккаунт временно ограничен в использовании системы.

{ICONS['info']} *Причина блокировки:* Нарушение правил системы
{ICONS['calendar']} *Дата разблокировки:* Через 7 дней

{ICONS['question']} Для обжалования решения используйте команду /appeal
        """
        send_rich_message(update, ban_message)
        return ConversationHandler.END
    
    # Приветственное сообщение
    welcome = system.settings["welcome_message"]
    
    keyboard_buttons = [
        [
            {"text": f"{ICONS['document']} Подать жалобу", "callback_data": "submit_report"},
            {"text": f"{ICONS['search']} Проверить статус", "callback_data": "check_status"}
        ],
        [
            {"text": f"{ICONS['question']} Задать вопрос", "callback_data": "ask_question"},
            {"text": f"{ICONS['info']} Правила системы", "callback_data": "show_rules"}
        ],
        [
            {"text": f"{ICONS['stats']} Статистика", "callback_data": "show_stats"},
            {"text": f"{ICONS['settings']} Настройки", "callback_data": "user_settings"}
        ]
    ]
    
    # Добавляем админ-панель для администраторов
    if user.id in system.admins:
        keyboard_buttons.append([
            {"text": f"{ICONS['shield']} Админ-панель", "callback_data": "admin_panel"}
        ])
    
    keyboard = create_keyboard(keyboard_buttons)
    send_rich_message(update, welcome, keyboard)
    
    return MAIN_MENU

def submit_report_start(update: Update, context: CallbackContext) -> int:
    """Начало подачи жалобы"""
    instruction = f"""
{ICONS['document']} *ПОДАЧА ОФИЦИАЛЬНОЙ ЖАЛОБЫ*

📋 *Процедура подачи:*
1. Укажите ссылку на нарушающий контент
2. Выберите категорию нарушения  
3. Подробно опишите ситуацию
4. Подтвердите отправку

🔗 *Форматы ссылок:*
• @username
• t.me/username
• https://t.me/username
• t.me/+InviteLink

⚠️ *Требования:*
• Минимум 20 символов описания
• Максимум 2000 символов
• Конкретные факты и детали

{ICONS['send']} Отправьте ссылку на проверяемый ресурс:
"""
    
    keyboard = create_keyboard([
        [{"text": f"{ICONS['back']} Назад", "callback_data": "main_menu"}]
    ])
    
    send_rich_message(update, instruction, keyboard)
    return LINK

def handle_link_input(update: Update, context: CallbackContext) -> int:
    """Обработка ввода ссылки"""
    link = update.message.text.strip()
    
    # Валидация ссылки
    pattern = r'^(?:@[A-Za-z0-9_]{5,}|(?:https?://)?t\.me/(?:[A-Za-z0-9_]{5,}|\+[A-Za-z0-9]+))$'
    
    if not re.match(pattern, link):
        error_msg = f"""
{ICONS['cross']} *НЕКОРРЕКТНАЯ ССЫЛКА*

Пожалуйста, проверьте формат ссылки:

{ICONS['link']} *Допустимые форматы:*
• @username (минимум 5 символов)
• t.me/username  
• https://t.me/username
• t.me/+InviteLink

{ICONS['warning']} *Примеры правильных ссылок:*
• @telegram
• t.me/telegram
• https://t.me/telegram

Повторите ввод:
"""
        send_rich_message(update, error_msg)
        return LINK
    
    # Проверяем лимит жалоб
    user = update.effective_user
    pending_count = len([r for r in system.reports.values() 
                        if r.user_id == user.id and r.status == "pending"])
    
    if pending_count >= system.settings["max_reports_per_user"]:
        limit_msg = f"""
{ICONS['warning']} *ПРЕВЫШЕН ЛИМИТ АКТИВНЫХ ОБРАЩЕНИЙ*

У вас уже {pending_count} ожидающих рассмотрения жалоб.

{ICONS['info']} Пожалуйста, дождитесь обработки текущих обращений 
перед подачей новых.

{ICONS['time']} Среднее время обработки: 24-48 часов
"""
        send_rich_message(update, limit_msg)
        return ConversationHandler.END
    
    context.user_data['link'] = link
    
    # Показываем категории нарушений
    return show_reason_selection(update, context)

def show_reason_selection(update: Update, context: CallbackContext) -> int:
    """Показ выбора причины"""
    reason_text = f"""
{ICONS['warning']} *ВЫБОР КАТЕГОРИИ НАРУШЕНИЯ*

🔗 *Указанный ресурс:* `{context.user_data['link']}`

{ICONS['info']} *Выберите наиболее подходящую категорию:*
"""
    
    # Группируем причины по серьезности
    critical_reasons = []
    high_reasons = []
    medium_reasons = []
    low_reasons = []
    
    for key, data in REASONS.items():
        if data["severity"] == "critical":
            critical_reasons.append((key, data))
        elif data["severity"] == "high":
            high_reasons.append((key, data))
        elif data["severity"] == "medium":
            medium_reasons.append((key, data))
        elif data["severity"] == "low":
            low_reasons.append((key, data))
    
    keyboard_buttons = []
    
    # Критические нарушения
    if critical_reasons:
        for key, data in critical_reasons:
            keyboard_buttons.append([
                {"text": f"{SEVERITY_COLORS['critical']} {data['text']}", 
                 "callback_data": f"reason_{key}"}
            ])
    
    # Высокие нарушения
    if high_reasons:
        for key, data in high_reasons:
            keyboard_buttons.append([
                {"text": f"{SEVERITY_COLORS['high']} {data['text']}", 
                 "callback_data": f"reason_{key}"}
            ])
    
    # Средние нарушения
    if medium_reasons:
        for key, data in medium_reasons:
            keyboard_buttons.append([
                {"text": f"{SEVERITY_COLORS['medium']} {data['text']}", 
                 "callback_data": f"reason_{key}"}
            ])
    
    # Низкие нарушения
    if low_reasons:
        for key, data in low_reasons:
            keyboard_buttons.append([
                {"text": f"{SEVERITY_COLORS['low']} {data['text']}", 
                 "callback_data": f"reason_{key}"}
            ])
    
    keyboard_buttons.append([
        {"text": f"{ICONS['back']} Назад", "callback_data": "back_to_link"},
        {"text": f"{ICONS['cross']} Отмена", "callback_data": "cancel_report"}
    ])
    
    keyboard = create_keyboard(keyboard_buttons)
    
    if update.callback_query:
        update.callback_query.edit_message_text(reason_text, keyboard, parse_mode=ParseMode.MARKDOWN)
    else:
        update.message.reply_text(reason_text, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN)
    
    return REASON

def handle_reason_selection(update: Update, context: CallbackContext) -> int:
    """Обработка выбора причины"""
    query = update.callback_query
    query.answer()
    
    if query.data == "back_to_link":
        return submit_report_start(update, context)
    
    if query.data == "cancel_report":
        cancel_msg = f"""
{ICONS['cross']} *ОТМЕНА ПОДАЧИ ЖАЛОБЫ*

Процедура подачи жалобы прервана.

{ICONS['home']} Для новой процедуры используйте /start
{ICONS['question']} По вопросам — /help
"""
        send_rich_message(update, cancel_msg)
        return ConversationHandler.END
    
    reason_key = query.data.replace("reason_", "")
    reason_data = REASONS.get(reason_key, REASONS["other"])
    
    context.user_data['reason'] = reason_key
    context.user_data['reason_data'] = reason_data
    
    # Показываем форму для описания
    description_text = f"""
{reason_data['icon']} *КАТЕГОРИЯ: {reason_data['text']}*

{SEVERITY_COLORS[reason_data['severity']]} *Уровень серьезности:* {reason_data['severity'].upper()}
📋 *Описание категории:* {reason_data['description']}

---
{ICONS['edit']} *ОПИСАНИЕ НАРУШЕНИЯ*

Пожалуйста, подробно опишите ситуацию:

{ICONS['info']} *Что указать:*
1. Конкретное содержание нарушения
2. Дата и время публикации  
3. Дополнительные доказательства
4. Ссылки на медиа-файлы (если есть)

{ICONS['warning']} *Требования:*
• Минимум: 20 символов
• Максимум: 2000 символов
• Без оскорблений и ненормативной лексики

{ICONS['send']} Введите описание нарушения:
"""
    
    keyboard = create_keyboard([
        [{"text": f"{ICONS['back']} Назад к категориям", "callback_data": "back_to_reasons"}],
        [{"text": f"{ICONS['cross']} Отмена", "callback_data": "cancel_report"}]
    ])
    
    query.edit_message_text(description_text, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN)
    return DESCRIPTION

def handle_description_input(update: Update, context: CallbackContext) -> int:
    """Обработка ввода описания"""
    description = update.message.text.strip()
    
    # Проверка длины
    if len(description) < 20:
        error_msg = f"""
{ICONS['cross']} *НЕДОСТАТОЧНО ПОДРОБНОЕ ОПИСАНИЕ*

Текущая длина: {len(description)} символов
Требуется минимум: 20 символов

{ICONS['info']} Пожалуйста, опишите нарушение более детально.
Укажите конкретные факты и обстоятельства.

Повторите ввод:
"""
        send_rich_message(update, error_msg)
        return DESCRIPTION
    
    if len(description) > 2000:
        error_msg = f"""
{ICONS['cross']} *ПРЕВЫШЕН ЛИМИТ СИМВОЛОВ*

Текущая длина: {len(description)} символов
Максимально допустимо: 2000 символов

{ICONS['info']} Пожалуйста, сократите описание, 
оставив только важные детали.

Повторите ввод:
"""
        send_rich_message(update, error_msg)
        return DESCRIPTION
    
    context.user_data['description'] = description
    
    # Показываем предварительный просмотр
    return show_report_preview(update, context)

def show_report_preview(update: Update, context: CallbackContext) -> int:
    """Показ предварительного просмотра жалобы"""
    link = context.user_data['link']
    reason_data = context.user_data['reason_data']
    description = context.user_data['description']
    
    preview_text = f"""
{ICONS['document']} *ПРЕДВАРИТЕЛЬНЫЙ ПРОСМОТР ЖАЛОБЫ*

📋 *СВОДКА ОБРАЩЕНИЯ*

{ICONS['link']} **Ресурс:** `{link}`
{reason_data['icon']} **Категория:** {reason_data['text']}
{SEVERITY_COLORS[reason_data['severity']]} **Уровень серьезности:** {reason_data['severity'].upper()}
📅 **Дата подачи:** {datetime.now().strftime('%d.%m.%Y %H:%M')}

---
{ICONS['edit']} **ОПИСАНИЕ:**

{description[:300]}...{' (полный текст будет доступен администраторам)' if len(description) > 300 else ''}

---
{ICONS['info']} *ПОДТВЕРЖДЕНИЕ ОТПРАВКИ*

✅ *Нажимая «Отправить», вы подтверждаете:*
1. Достоверность предоставленной информации
2. Отсутствие заведомо ложных сведений
3. Согласие с правилами системы

⚠️ *Заведомо ложный донос преследуется по закону РФ*
"""
    
    keyboard_buttons = [
        [
            {"text": f"{ICONS['check']} Подтвердить и отправить", "callback_data": "confirm_report"},
            {"text": f"{ICONS['edit']} Редактировать описание", "callback_data": "edit_description"}
        ],
        [
            {"text": f"{ICONS['back']} Изменить категорию", "callback_data": "change_reason"},
            {"text": f"{ICONS['trash']} Отменить", "callback_data": "cancel_report"}
        ]
    ]
    
    keyboard = create_keyboard(keyboard_buttons)
    
    if update.callback_query:
        update.callback_query.edit_message_text(preview_text, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN)
    else:
        update.message.reply_text(preview_text, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN)
    
    return CONFIRM

def handle_report_confirmation(update: Update, context: CallbackContext) -> int:
    """Обработка подтверждения жалобы"""
    query = update.callback_query
    query.answer()
    
    if query.data == "edit_description":
        query.edit_message_text(
            f"{ICONS['edit']} *РЕДАКТИРОВАНИЕ ОПИСАНИЯ*\n\nВведите исправленное описание:",
            parse_mode=ParseMode.MARKDOWN
        )
        return DESCRIPTION
    
    if query.data == "change_reason":
        return show_reason_selection(update, context)
    
    if query.data == "cancel_report":
        cancel_msg = f"""
{ICONS['cross']} *ОТМЕНА ПОДАЧИ ЖАЛОБЫ*

Жалоба не была отправлена.

{ICONS['home']} Для новой процедуры используйте /start
"""
        query.edit_message_text(cancel_msg, parse_mode=ParseMode.MARKDOWN)
        return ConversationHandler.END
    
    # Создаем жалобу
    user = update.effective_user
    report = system.create_report(
        user_id=user.id,
        username=user.username,
        channel_link=context.user_data['link'],
        reason_key=context.user_data['reason'],
        description=context.user_data['description']
    )
    
    # Отправляем подтверждение пользователю
    success_msg = f"""
{ICONS['check']} *ЖАЛОБА УСПЕШНО ПОДАНА*

🎯 **Номер обращения:** `{report.report_id}`
📅 **Дата регистрации:** {report.created_at}
⚖️ **Категория:** {report.reason}
⚠️ **Приоритет:** {report.priority}/4

---
{ICONS['info']} *ЧТО ДАЛЬШЕ?*

1. {ICONS['time']} *Срок рассмотрения:* 24-72 часа
2. {ICONS['search']} *Проверить статус:* /status
3. {ICONS['question']} *Вопросы по обращению:* /question

{ICONS['shield']} *ВАЖНО:* Обращение будет рассмотрено коллегиально 
независимыми модераторами. Вы получите уведомление о результате.

📞 *Поддержка:* {OWNER_USERNAME}
"""
    
    query.edit_message_text(success_msg, parse_mode=ParseMode.MARKDOWN)
    
    # Очищаем данные
    context.user_data.clear()
    
    return ConversationHandler.END

# Админ-панель
def admin_panel(update: Update, context: CallbackContext):
    """Панель администратора"""
    user = update.effective_user
    
    if user.id not in system.admins:
        send_rich_message(update, 
            f"{ICONS['lock']} *ДОСТУП ЗАПРЕЩЕН*\n\nЭта функция доступна только администраторам.")
        return
    
    admin = system.admins[user.id]
    stats = system.stats
    
    admin_text = f"""
{ICONS['shield']} *АДМИНИСТРАТИВНАЯ ПАНЕЛЬ*

{admin.display_name} • {ROLES[admin.role]['icon']} {ROLES[admin.role]['name']}
📊 ID сессии: {datetime.now().strftime('%H%M%S')}

---
{ICONS['stats']} *СИСТЕМНАЯ СТАТИСТИКА*

📨 *Жалобы:*
  • Всего: {stats.total_reports}
  • Ожидают: {stats.pending_reports}
  • Обработано: {stats.processed_reports}
  • Сегодня: {stats.today_reports}

👥 *Персонал:*
  • Всего: {stats.total_admins}
  • Активно: {stats.active_admins}

🚫 *Блокировки:*
  • Всего: {stats.total_bans}
  • Активно: {stats.active_bans}

---
{ICONS['settings']} *УПРАВЛЕНИЕ СИСТЕМОЙ*
"""
    
    keyboard_buttons = []
    
    # Основные функции
    keyboard_buttons.append([
        {"text": f"{ICONS['search']} Ожидающие жалобы", "callback_data": "admin_pending"},
        {"text": f"{ICONS['stats']} Детальная статистика", "callback_data": "admin_stats"}
    ])
    
    # Управление контентом
    keyboard_buttons.append([
        {"text": f"{ICONS['document']} Архив жалоб", "callback_data": "admin_archive"},
        {"text": f"{ICONS['ban']} Управление блокировками", "callback_data": "admin_bans"}
    ])
    
    # Управление пользователями
    keyboard_buttons.append([
        {"text": f"{ICONS['users']} Поиск пользователя", "callback_data": "admin_search"},
        {"text": f"{ICONS['question']} Вопросы пользователей", "callback_data": "admin_questions"}
    ])
    
    # Управление персоналом (только для владельца и суперадмина)
    if admin.role in ["owner", "superadmin"]:
        keyboard_buttons.append([
            {"text": f"{ICONS['users']} Управление персоналом", "callback_data": "admin_manage"},
            {"text": f"{ICONS['settings']} Настройки системы", "callback_data": "admin_system_settings"}
        ])
    
    # Системные функции
    keyboard_buttons.append([
        {"text": f"{ICONS['info']} Логи системы", "callback_data": "admin_logs"},
        {"text": f"{ICONS['send']} Рассылка", "callback_data": "admin_broadcast"}
    ])
    
    # Навигация
    keyboard_buttons.append([
        {"text": f"{ICONS['home']} Главная", "callback_data": "main_menu"},
        {"text": f"{ICONS['back']} Закрыть панель", "callback_data": "close_admin"}
    ])
    
    keyboard = create_keyboard(keyboard_buttons)
    
    if update.callback_query:
        update.callback_query.edit_message_text(admin_text, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN)
    else:
        send_rich_message(update, admin_text, keyboard)

def admin_pending_reports(update: Update, context: CallbackContext):
    """Просмотр ожидающих жалоб"""
    query = update.callback_query
    query.answer()
    
    pending_reports = [r for r in system.reports.values() if r.status == "pending"]
    
    if not pending_reports:
        query.edit_message_text(
            f"{ICONS['check']} *НЕТ ОЖИДАЮЩИХ ЖАЛОБ*\n\nВсе обращения обработаны.",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    
    # Сортируем по приоритету
    pending_reports.sort(key=lambda x: (-x.priority, x.created_at))
    
    # Показываем первую жалобу
    context.user_data['admin_current_report'] = 0
    context.user_data['admin_report_list'] = [r.report_id for r in pending_reports]
    
    show_report_to_admin(update, context, pending_reports[0])

def show_report_to_admin(update: Update, context: CallbackContext, report: UserReport):
    """Показ жалобы администратору"""
    # Определяем цвет приоритета
    priority_colors = {4: "🔴", 3: "🟠", 2: "🟡", 1: "🟢"}
    
    report_text = f"""
{priority_colors.get(report.priority, '⚪')} *ЖАЛОБА #{report.report_id}*

{ICONS['document']} **КАТЕГОРИЯ:** {report.reason}
{ICONS['warning']} **ПРИОРИТЕТ:** {report.priority}/4 ({report.severity.upper()})
{ICONS['calendar']} **ДАТА ПОДАЧИ:** {report.created_at}

{ICONS['link']} **РЕСУРС:** `{report.channel_link}`
{ICONS['users']} **ЗАЯВИТЕЛЬ:** ID {report.user_id}

---
{ICONS['edit']} **ОПИСАНИЕ:**

{report.description}

---
{ICONS['info']} *СТАТУС:* ОЖИДАЕТ РАССМОТРЕНИЯ
"""
    
    keyboard_buttons = []
    
    # Основные действия
    action_row = [
        {"text": f"{ICONS['check']} Принять", "callback_data": f"admin_approve_{report.report_id}"},
        {"text": f"{ICONS['cross']} Отклонить", "callback_data": f"admin_reject_{report.report_id}"}
    ]
    
    if report.severity in ["critical", "high"]:
        action_row.append({"text": f"{ICONS['ban']} Бан автора", "callback_data": f"admin_ban_user_{report.user_id}"})
    
    keyboard_buttons.append(action_row)
    
    # Дополнительные действия
    keyboard_buttons.append([
        {"text": f"{ICONS['question']} Запросить детали", "callback_data": f"admin_request_details_{report.report_id}"},
        {"text": f"{ICONS['send']} Ответить заявителю", "callback_data": f"admin_reply_{report.report_id}"}
    ])
    
    # Навигация
    current_idx = context.user_data['admin_current_report']
    total_reports = len(context.user_data['admin_report_list'])
    
    keyboard_buttons.append([
        {"text": f"◀️ Предыдущая", "callback_data": "admin_prev_report"},
        {"text": f"{current_idx + 1}/{total_reports}", "callback_data": "admin_report_count"},
        {"text": f"Следующая ▶️", "callback_data": "admin_next_report"}
    ])
    
    # Возврат
    keyboard_buttons.append([
        {"text": f"{ICONS['shield']} В панель", "callback_data": "admin_panel"},
        {"text": f"{ICONS['cross']} Пропустить", "callback_data": "admin_skip_report"}
    ])
    
    keyboard = create_keyboard(keyboard_buttons)
    
    query = update.callback_query
    query.edit_message_text(report_text, reply_markup=keyboard, parse_mode=ParseMode.MARKDOWN)

# Обработчики Callback Query
def handle_callback_query(update: Update, context: CallbackContext):
    """Обработчик всех callback запросов"""
    query = update.callback_query
    data = query.data
    
    try:
        # Главное меню
        if data == "main_menu":
            return start_command(update, context)
        
        # Подача жалобы
        elif data == "submit_report":
            return submit_report_start(update, context)
        
        # Админ-панель
        elif data == "admin_panel":
            admin_panel(update, context)
        
        # Ожидающие жалобы
        elif data == "admin_pending":
            admin_pending_reports(update, context)
        
        # Навигация по отчетам
        elif data == "admin_next_report":
            handle_admin_navigation(update, context, "next")
        elif data == "admin_prev_report":
            handle_admin_navigation(update, context, "prev")
        
        # Другие действия
        elif data.startswith("admin_approve_"):
            handle_admin_approve(update, context)
        elif data.startswith("admin_reject_"):
            handle_admin_reject(update, context)
        
        # Информационные кнопки
        elif data == "show_rules":
            show_system_rules(update, context)
        elif data == "show_stats":
            show_system_stats(update, context)
        
        # Отмена
        elif data in ["cancel_report", "close_admin", "back"]:
            query.edit_message_text(
                f"{ICONS['cross']} *Действие отменено*\n\nИспользуйте /start для продолжения.",
                parse_mode=ParseMode.MARKDOWN
            )
        
        else:
            query.answer(f"Действие: {data}")
    
    except Exception as e:
        logger.error(f"Ошибка обработки callback: {e}")
        query.answer("⚠️ Произошла ошибка")

def handle_admin_navigation(update: Update, context: CallbackContext, direction: str):
    """Навигация по отчетам в админ-панели"""
    query = update.callback_query
    query.answer()
    
    if 'admin_current_report' not in context.user_data:
        return
    
    current_idx = context.user_data['admin_current_report']
    report_ids = context.user_data['admin_report_list']
    
    if direction == "next":
        if current_idx < len(report_ids) - 1:
            context.user_data['admin_current_report'] = current_idx + 1
        else:
            context.user_data['admin_current_report'] = 0
    elif direction == "prev":
        if current_idx > 0:
            context.user_data['admin_current_report'] = current_idx - 1
        else:
            context.user_data['admin_current_report'] = len(report_ids) - 1
    
    new_idx = context.user_data['admin_current_report']
    report_id = report_ids[new_idx]
    report = system.reports.get(report_id)
    
    if report:
        show_report_to_admin(update, context, report)

def handle_admin_approve(update: Update, context: CallbackContext):
    """Обработка принятия жалобы администратором"""
    query = update.callback_query
    query.answer()
    
    report_id = query.data.replace("admin_approve_", "")
    report = system.reports.get(report_id)
    
    if not report:
        query.answer("Жалоба не найдена")
        return
    
    # Обновляем статус
    report.status = "approved"
    report.admin_id = update.effective_user.id
    report.admin_username = system.admins[update.effective_user.id].display_name
    report.action_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Сохраняем изменения
    system.save_all_data()
    system.update_stats()
    
    # Уведомляем пользователя
    user_notification = f"""
{ICONS['check']} *ВАША ЖАЛОБА ПРИНЯТА*

🎯 **Номер обращения:** `{report.report_id}`
✅ **Статус:** Принято к исполнению
👨‍⚖️ **Рассмотрено:** Администрация системы
📅 **Дата решения:** {report.action_date}

{ICONS['info']} *ЧТО ДАЛЬШЕ?*
Принятые меры зависят от категории нарушения.
Вы получите дополнительную информацию при необходимости.

📞 *Вопросы:* {OWNER_USERNAME}
"""
    
    try:
        context.bot.send_message(
            chat_id=report.user_id,
            text=user_notification,
            parse_mode=ParseMode.MARKDOWN
        )
    except Exception as e:
        logger.error(f"Не удалось уведомить пользователя: {e}")
    
    # Обновляем интерфейс администратора
    success_msg = f"""
{ICONS['check']} *ЖАЛОБА ПРИНЯТА*

✅ **Номер:** `{report.report_id}`
✅ **Категория:** {report.reason}
✅ **Пользователь уведомлен**

{ICONS['info']} Заявление перемещено в архив.
"""
    
    query.edit_message_text(success_msg, parse_mode=ParseMode.MARKDOWN)

def handle_admin_reject(update: Update, context: CallbackContext):
    """Обработка отклонения жалобы администратором"""
    query = update.callback_query
    query.answer()
    
    report_id = query.data.replace("admin_reject_", "")
    report = system.reports.get(report_id)
    
    if not report:
        query.answer("Жалоба не найдена")
        return
    
    # Обновляем статус
    report.status = "rejected"
    report.admin_id = update.effective_user.id
    report.admin_username = system.admins[update.effective_user.id].display_name
    report.action_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report.updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report.admin_comment = "Отклонено модератором"
    
    # Сохраняем изменения
    system.save_all_data()
    system.update_stats()
    
    # Уведомляем пользователя
    user_notification = f"""
{ICONS['cross']} *ВАША ЖАЛОБА ОТКЛОНЕНА*

🎯 **Номер обращения:** `{report.report_id}`
❌ **Статус:** Отклонено
👨‍⚖️ **Рассмотрено:** Администрация системы
📅 **Дата решения:** {report.action_date}

{ICONS['info']} *ПРИЧИНА ОТКЛОНЕНИЯ:*
Недостаточно оснований для принятия мер.

{ICONS['question']} *ЕСЛИ ВЫ НЕ СОГЛАСНЫ:*
Вы можете обжаловать решение в течение 7 дней.
Используйте команду /appeal

📞 *Поддержка:* {OWNER_USERNAME}
"""
    
    try:
        context.bot.send_message(
            chat_id=report.user_id,
            text=user_notification,
            parse_mode=ParseMode.MARKDOWN
        )
    except Exception as e:
        logger.error(f"Не удалось уведомить пользователя: {e}")
    
    # Обновляем интерфейс администратора
    reject_msg = f"""
{ICONS['cross']} *ЖАЛОБА ОТКЛОНЕНА*

❌ **Номер:** `{report.report_id}`
❌ **Категория:** {report.reason}
❌ **Пользователь уведомлен**

{ICONS['info']} Заявление перемещено в архив.
"""
    
    query.edit_message_text(reject_msg, parse_mode=ParseMode.MARKDOWN)

def show_system_rules(update: Update, context: CallbackContext):
    """Показ правил системы"""
    rules = system.settings["rules"]
    
    keyboard = create_keyboard([
        [{"text": f"{ICONS['check']} Принять правила", "callback_data": "accept_rules"}],
        [{"text": f"{ICONS['back']} Назад", "callback_data": "main_menu"}]
    ])
    
    send_rich_message(update, rules, keyboard)

def show_system_stats(update: Update, context: CallbackContext):
    """Показ статистики системы"""
    stats = system.stats
    
    stats_text = f"""
{ICONS['stats']} *СТАТИСТИКА СИСТЕМЫ*

{ICONS['shield']} *{SYSTEM_NAME}* v{SYSTEM_VERSION}

---
{ICONS['document']} *ЖАЛОБЫ:*
  • Всего обработано: {stats.total_reports}
  • Ожидают рассмотрения: {stats.pending_reports}
  • Обработано сегодня: {stats.today_reports}
  • Процент обработки: {(stats.processed_reports / stats.total_reports * 100) if stats.total_reports > 0 else 0:.1f}%

---
{ICONS['users']} *ПОЛЬЗОВАТЕЛИ:*
  • Всего администраторов: {stats.total_admins}
  • Активных модераторов: {stats.active_admins}
  • Активных блокировок: {stats.active_bans}

---
{ICONS['time']} *ПРОИЗВОДИТЕЛЬНОСТЬ:*
  • Среднее время ответа: {stats.avg_response_time:.1f} ч
  • Время работы системы: {stats.uptime_days} дней

---
{ICONS['info']} *ПОСЛЕДНЕЕ ОБНОВЛЕНИЕ:* {datetime.now().strftime('%d.%m.%Y %H:%M')}
"""
    
    keyboard = create_keyboard([
        [{"text": f"{ICONS['home']} Главная", "callback_data": "main_menu"}],
        [{"text": f"{ICONS['shield']} Админ-статистика", "callback_data": "admin_stats"}]
    ])
    
    send_rich_message(update, stats_text, keyboard)

# Основная функция
def main():
    """Основная функция запуска бота"""
    # Создаем Updater с персистентностью
    persistence = PicklePersistence(filename='bot_persistence.pickle')
    updater = Updater(BOT_TOKEN, persistence=persistence, use_context=True)
    
    dispatcher = updater.dispatcher
    
    # Обработчик команды /start
    dispatcher.add_handler(CommandHandler('start', start_command))
    
    # Обработчик команды /admin
    dispatcher.add_handler(CommandHandler('admin', admin_panel))
    
    # Обработчик команды /stats
    dispatcher.add_handler(CommandHandler('stats', show_system_stats))
    
    # Обработчик команды /rules
    dispatcher.add_handler(CommandHandler('rules', show_system_rules))
    
    # Обработчик команды /help
    dispatcher.add_handler(CommandHandler('help', 
        lambda u, c: send_rich_message(u, 
            f"{ICONS['info']} *ПОМОЩЬ*\n\n"
            f"{ICONS['document']} /start - Главное меню\n"
            f"{ICONS['shield']} /admin - Админ-панель (если доступно)\n"
            f"{ICONS['stats']} /stats - Статистика системы\n"
            f"{ICONS['info']} /rules - Правила системы\n"
            f"{ICONS['question']} /help - Эта справка\n\n"
            f"📞 *Поддержка:* {OWNER_USERNAME}"
        )
    ))
    
    # ConversationHandler для подачи жалоб
    report_conv_handler = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(submit_report_start, pattern='^submit_report$')
        ],
        states={
            LINK: [MessageHandler(Filters.text & ~Filters.command, handle_link_input)],
            REASON: [CallbackQueryHandler(handle_reason_selection, pattern='^(reason_|back_to_link|cancel_report)')],
            DESCRIPTION: [MessageHandler(Filters.text & ~Filters.command, handle_description_input)],
            CONFIRM: [CallbackQueryHandler(handle_report_confirmation, pattern='^(confirm_report|edit_description|change_reason|cancel_report)')]
        },
        fallbacks=[
            CommandHandler('cancel', 
                lambda u, c: send_rich_message(u, 
                    f"{ICONS['cross']} *Процедура отменена*\n\nИспользуйте /start для продолжения."
                )
            )
        ],
        name="report_conversation",
        persistent=True
    )
    
    dispatcher.add_handler(report_conv_handler)
    
    # Обработчик callback запросов
    dispatcher.add_handler(CallbackQueryHandler(handle_callback_query))
    
    # Обработчик ошибок
    def error_handler(update: Update, context: CallbackContext):
        logger.error(f"Ошибка: {context.error}", exc_info=context.error)
        if update and update.effective_chat:
            send_rich_message(update, 
                f"{ICONS['cross']} *Произошла ошибка*\n\n"
                f"Пожалуйста, попробуйте позже или обратитесь в поддержку: {OWNER_USERNAME}"
            )
    
    dispatcher.add_error_handler(error_handler)
    
    # Запуск бота
    updater.start_polling()
    
    print(f"""
{'='*60}
{ICONS['shield']} {SYSTEM_NAME} v{SYSTEM_VERSION}
{'='*60}

✅ Бот успешно запущен!
🔗 Токен: {BOT_TOKEN[:10]}...
👑 Владелец: {OWNER_USERNAME}
📊 Статистика: /stats
🛡️ Админ-панель: /admin

📈 Система готова к работе:
• 11 категорий жалоб
• Полная анонимность администраторов
• Профессиональный интерфейс
• Расширенная статистика
• Управление блокировками

📝 Для начала работы пользователя: /start
{'='*60}
    """)
    
    updater.idle()

if __name__ == '__main__':
    main()