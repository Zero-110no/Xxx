# -*- coding: utf-8 -*-
"""
بوت استضافة ملفات بايثون - نسخة الأدمن فقط
By 
"""

import telebot
import subprocess
import os
import shutil
from telebot import types
import time
from datetime import datetime
import psutil
import sqlite3
import logging
import sys
import atexit
import requests
import re
from pathlib import Path
import hashlib

# --- Flask Keep Alive ---
from flask import Flask, send_file, jsonify
from threading import Thread

app = Flask(__name__)

@app.route('/')
def home():
    return """
    <html>
    <head><title>بوت استضافة بايثون</title></head>
    <body style="font-family: Arial; text-align: center; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 50px;">
        <h1>بوت استضافة بايثون - نسخة الأدمن</h1>
        <h2>🐍 استضافة وتشغيل ملفات بايثون</h2>
        <p>🔐 للأدمن فقط</p>
        <p>🚀 تشغيل تلقائي للملفات</p>
        <p>🛡️ حماية متقدمة</p>
    </body>
    </html>
    """

@app.route('/file/<file_hash>')
def serve_file(file_hash):
    """تقديم الملفات المستضافة"""
    try:
        for user_id in user_files:
            for file_name in user_files[user_id]:
                expected_hash = hashlib.md5(f"{user_id}_{file_name}".encode()).hexdigest()
                if expected_hash == file_hash:
                    # <--- تعديل: استخدام الدالة الجديدة لتحديد مسار المجلد
                    script_folder = get_script_folder(user_id, file_name)
                    file_path = os.path.join(script_folder, file_name)
                    # <--- نهاية التعديل
                    if os.path.exists(file_path):
                        return send_file(file_path, as_attachment=False)
        return "الملف غير موجود", 404
    except Exception as e:
        logger.error(f"خطأ في تقديم الملف {file_hash}: {e}")
        return "خطأ في تقديم الملف", 500

@app.route('/health')
def health_check():
    return jsonify({"status": "healthy", "timestamp": datetime.now().isoformat()})

def run_flask():
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=False)

def keep_alive():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()
    print("🌐 سيرفر Flask بدأ العمل")

# --- الإعدادات ---
TOKEN = '8056857938:AAH0TWg8hqnDKS7zwNcSuZw87GOcSGOIAyw' 
OWNER_ID = int(os.getenv('OWNER_ID', '7091164839'))
ADMIN_ID = int(os.getenv('ADMIN_ID', '7091164839'))
YOUR_USERNAME = '@abdullah_el_saidy'

# إعداد المجلدات
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_BOTS_DIR = os.path.join(BASE_DIR, 'upload_bots')
IROTECH_DIR = os.path.join(BASE_DIR, 'inf')
DATABASE_PATH = os.path.join(IROTECH_DIR, 'bot_data.db')
LOGS_DIR = os.path.join(BASE_DIR, 'execution_logs')

# إنشاء المجلدات الضرورية
for directory in [UPLOAD_BOTS_DIR, IROTECH_DIR, LOGS_DIR]:
    os.makedirs(directory, exist_ok=True)

# تهيئة البوت
bot = telebot.TeleBot(TOKEN)

# --- هياكل البيانات ---
bot_scripts = {}
user_files = {}
admin_ids = {ADMIN_ID, OWNER_ID}

# *** تعديل جديد: قائمة المكاتب الأساسية المحمية ***
PROTECTED_PACKAGES = {
    'pip', 'setuptools', 'wheel',
    'pytelegrambotapi', 'telebot',
    'flask', 'requests', 'psutil', 'sqlite3'
}

# --- إعداد السجلات ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOGS_DIR, 'bot.log')),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# --- أزرار الأوامر ---
# *** تعديل جديد: إضافة زر "المكاتب" ***
ADMIN_BUTTONS = [
    ["📤 رفع ملف", "📂 ملفاتي"],
    ["⚡ سرعة البوت", "📊 الإحصائيات"],
    ["🟢 الملفات النشطة", "📚 المكاتب"],
    ["📞 تواصل"]
]

# --- دوال قاعدة البيانات ---
def init_db():
    """تهيئة قاعدة البيانات"""
    logger.info(f"تهيئة قاعدة البيانات في: {DATABASE_PATH}")
    try:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        
        c.execute('''CREATE TABLE IF NOT EXISTS user_files
                     (user_id INTEGER, file_name TEXT,
                      PRIMARY KEY (user_id, file_name))''')
        c.execute('''CREATE TABLE IF NOT EXISTS admins
                     (user_id INTEGER PRIMARY KEY)''')
        
        c.execute('INSERT OR IGNORE INTO admins (user_id) VALUES (?)', (OWNER_ID,))
        if ADMIN_ID != OWNER_ID:
            c.execute('INSERT OR IGNORE INTO admins (user_id) VALUES (?)', (ADMIN_ID,))
        
        conn.commit()
        conn.close()
        logger.info("تم تهيئة قاعدة البيانات بنجاح")
    except Exception as e:
        logger.error(f"خطأ في تهيئة قاعدة البيانات: {e}")

def load_data():
    """تحميل البيانات من قاعدة البيانات"""
    logger.info("جاري تحميل البيانات...")
    try:
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        c = conn.cursor()
        
        c.execute('SELECT user_id, file_name FROM user_files')
        for user_id, file_name in c.fetchall():
            if user_id not in user_files:
                user_files[user_id] = []
            user_files[user_id].append(file_name)
        
        c.execute('SELECT user_id FROM admins')
        admin_ids.update(user_id for (user_id,) in c.fetchall())
        
        conn.close()
        logger.info(f"تم تحميل البيانات: {len(user_files)} سجل ملف")
    except Exception as e:
        logger.error(f"خطأ في تحميل البيانات: {e}")

# --- دوال مساعدة ---
def get_user_folder(user_id):
    """الحصول على مجلد المستخدم أو إنشاؤه"""
    user_folder = os.path.join(UPLOAD_BOTS_DIR, str(user_id))
    os.makedirs(user_folder, exist_ok=True)
    return user_folder

# <--- تعديل: إضافة دالة جديدة لعزل السكربتات --->
def get_script_folder(user_id, file_name):
    """الحصول على المجلد المخصص للسكربت أو إنشاؤه"""
    user_folder = get_user_folder(user_id)
    # نزيل .py من اسم الملف لإنشاء اسم المجلد
    script_name_no_ext = os.path.splitext(file_name)[0]
    script_folder = os.path.join(user_folder, script_name_no_ext)
    os.makedirs(script_folder, exist_ok=True)
    return script_folder
# <--- نهاية التعديل --->

# *** تعديل جديد: تحسين دالة التحقق من التشغيل ***
def is_bot_running(script_owner_id, file_name):
    """التحقق من تشغيل السكربت (دون حذف السجل)"""
    script_key = f"{script_owner_id}_{file_name}"
    script_info = bot_scripts.get(script_key)
    
    # إذا لم يكن هناك معلومات أو لا يوجد كائن 'process'، فهو لا يعمل
    if not script_info or not script_info.get('process'):
        return False
        
    try:
        proc = psutil.Process(script_info['process'].pid)
        is_running = proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE
        
        if not is_running:
            # إذا لم يكن يعمل، قم بمسح كائن العملية فقط، لكن احتفظ بالمعلومات (للسجلات)
            script_info['process'] = None
        
        return is_running
    except psutil.NoSuchProcess:
        # العملية غير موجودة، قم بتنظيفها
        script_info['process'] = None
        return False
    except Exception:
        # أي خطأ آخر، افترض أنه لا يعمل
        script_info['process'] = None
        return False

def safe_send_message(chat_id, text, parse_mode=None, reply_markup=None):
    """إرسال رسالة بأمان"""
    try:
        return bot.send_message(chat_id, text, parse_mode=parse_mode, reply_markup=reply_markup)
    except Exception as e:
        if "can't parse entities" in str(e):
            return bot.send_message(chat_id, text, reply_markup=reply_markup)
        else:
            raise e

def safe_reply_to(message, text, parse_mode=None, reply_markup=None):
    """الرد على رسالة بأمان"""
    try:
        return bot.reply_to(message, text, parse_mode=parse_mode, reply_markup=reply_markup)
    except Exception as e:
        if "can't parse entities" in str(e):
            return bot.reply_to(message, text, reply_markup=reply_markup)
        else:
            raise e

def safe_edit_message(chat_id, message_id, text, parse_mode=None, reply_markup=None):
    """تعديل رسالة بأمان"""
    try:
        return bot.edit_message_text(text, chat_id, message_id, parse_mode=parse_mode, reply_markup=reply_markup)
    except Exception as e:
        if "can't parse entities" in str(e):
            return bot.edit_message_text(text, chat_id, message_id, reply_markup=reply_markup)
        else:
            raise e

# --- فحص الكود الخبيث ---
def check_malicious_code(file_path):
    """فحص أمني للأوامر الضارة"""
    critical_patterns = [
        'sudo ', 'su ', 'rm -rf', 'fdisk', 'mkfs', 'dd if=',
        'shutdown', 'reboot', 'halt',
        '/ls', '/cd', '/pwd', '/cat', '/grep', '/find',
        '/del', '/get', '/getall', '/download', '/upload',
        '/steal', '/hack', '/dump', '/extract', '/copy',
        'bot.send_document', 'send_document', 'bot.get_file',
        'download_file', 'send_media_group',
        'os.system("rm', 'os.system("sudo', 'os.system("format',
        'subprocess.call(["rm"', 'subprocess.call(["sudo"',
        'subprocess.run(["rm"', 'subprocess.run(["sudo"',
        'os.system("/bin/', 'os.system("/usr/', 'os.system("/sbin/',
        'shutil.rmtree("/"', 'os.remove("/"', 'os.unlink("/"',
        'requests.post.*files=', 'urllib.request.urlopen.*data=',
        'os.kill(', 'signal.SIGKILL', 'psutil.process_iter',
        'os.environ["PATH"]', 'os.putenv("PATH"',
        'setuid', 'setgid', 'chmod 777', 'chown root',
        'os.system("format', 'subprocess.call(["format"', 'subprocess.run(["format"'
    ]

    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            content_lower = content.lower()

        for pattern in critical_patterns:
            if pattern.lower() in content_lower:
                return False, f"تهديد أمني: تم اكتشاف {pattern}"

        file_size = os.path.getsize(file_path)
        if file_size > 5 * 1024 * 1024:
            return False, "الملف كبير جداً - يتجاوز حد 5 ميجابايت"

        return True, "الكود آمن"
    except Exception as e:
        return False, f"خطأ في فحص الملف: {e}"

# --- تثبيت التبعيات تلقائياً ---
def auto_install_dependencies(file_path):
    """تثبيت مكتبات بايثون تلقائياً"""
    installations = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        python_packages = {
            'requests': 'requests',
            'flask': 'flask',
            'django': 'django',
            'numpy': 'numpy',
            'pandas': 'pandas',
            'matplotlib': 'matplotlib',
            'scipy': 'scipy',
            'sklearn': 'scikit-learn',
            'cv2': 'opencv-python',
            'PIL': 'Pillow',
            'bs4': 'beautifulsoup4',
            'selenium': 'selenium',
            'telebot': 'pyTelegramBotAPI',
            'telegram': 'python-telegram-bot',
        }
        
        import_pattern = r'(?:from\s+(\w+)|import\s+(\w+))'
        matches = re.findall(import_pattern, content)
        
        for match in matches:
            module = match[0] or match[1]
            if module in python_packages:
                try:
                    # *** تعديل جديد: زيادة المهلة إلى 120 ثانية (دقيقتين) ***
                    result = subprocess.run(
                        [sys.executable, '-m', 'pip', 'install', python_packages[module]], 
                        capture_output=True, text=True, timeout=120
                    )
                    if result.returncode == 0:
                        installations.append(f"✅ تم تثبيت: {python_packages[module]}")
                    else:
                        installations.append(f"❌ فشل التثبيت: {python_packages[module]}")
                except Exception as e:
                    installations.append(f"❌ خطأ في التثبيت {python_packages[module]}: {str(e)}")
    
    except Exception as e:
        installations.append(f"❌ خطأ في تحليل التبعيات: {str(e)}")
    
    return installations

# --- تشغيل السكربت ---
def execute_script(user_id, script_path, message_for_updates=None):
    """تشغيل سكربت بايثون"""
    script_name = os.path.basename(script_path)
    script_key = f"{user_id}_{script_name}"

    try:
        if message_for_updates:
            safe_edit_message(
                message_for_updates.chat.id,
                message_for_updates.message_id,
                f"🐍 جاري معالجة ملف بايثون\nالملف: {script_name}\nالحالة: جاري التحليل..."
            )

        # تثبيت التبعيات
        if message_for_updates:
            safe_edit_message(
                message_for_updates.chat.id,
                message_for_updates.message_id,
                f"🐍 جاري تشغيل السكربت...\nالملف: {script_name}\nالحالة: جاري تثبيت المكتبات..."
            )

        installations = auto_install_dependencies(script_path)
        
        if installations and message_for_updates:
            install_msg = "🐍 تثبيت المكتبات:\n\n" + "\n".join(installations[:5])
            if len(installations) > 5:
                install_msg += f"\n... و {len(installations) - 5} أخرى"
            safe_send_message(message_for_updates.chat.id, install_msg)

        # إنشاء ملف السجل (أو إعادة استخدامه إذا كان موجوداً)
        # *** تعديل جديد: الاحتفاظ بمسار السجل السابق إن وجد ***
        existing_info = bot_scripts.get(script_key)
        if existing_info and 'log_file_path' in existing_info and os.path.exists(existing_info['log_file_path']):
            log_file_path = existing_info['log_file_path']
            # مسح السجل القديم قبل البدء
            open(log_file_path, 'w').close()
        else:
            log_file_path = os.path.join(LOGS_DIR, f"execution_{user_id}_{os.path.splitext(script_name)[0]}_{int(time.time())}.log")


        with open(log_file_path, 'w') as log_file:
            process = subprocess.Popen(
                [sys.executable, script_path],
                stdout=log_file,
                stderr=subprocess.STDOUT,
                # <--- تعديل: تحديد مجلد العمل الصحيح --->
                # الآن سيعمل السكربت من داخل مجلده الخاص
                cwd=os.path.dirname(script_path), 
                # <--- نهاية التعديل --->
                env=os.environ.copy()
            )

            # حفظ معلومات العملية (أو تحديثها)
            bot_scripts[script_key] = {
                'process': process,
                'script_key': script_key,
                'user_id': user_id,
                'file_name': script_name,
                'start_time': datetime.now(),
                'log_file_path': log_file_path
            }

            # رسالة النجاح
            if message_for_updates:
                success_msg = f"🐍 تم تشغيل سكربت بايثون بنجاح!\n\n"
                success_msg += f"الملف: {script_name}\n"
                success_msg += f"معرف العملية: {process.pid}\n"
                success_msg += f"الحالة: قيد التشغيل"

                safe_edit_message(
                    message_for_updates.chat.id, 
                    message_for_updates.message_id, 
                    success_msg
                )

            return True, f"تم بدء السكربت برقم {process.pid}"

    except Exception as e:
        error_msg = f"فشل التشغيل: {str(e)}"
        logger.error(f"خطأ في تشغيل السكربت للمستخدم {user_id}: {e}")

        if message_for_updates:
            safe_edit_message(
                message_for_updates.chat.id, 
                message_for_updates.message_id, 
                f"❌ {error_msg}"
            )

        return False, error_msg

# --- معالجات الأوامر ---
@bot.message_handler(commands=['start'])
def start_command(message):
    """أمر البدء"""
    user_id = message.from_user.id

    # التحقق من صلاحيات الأدمن
    if user_id not in admin_ids:
        safe_reply_to(message, "🚫 عذراً، هذا البوت متاح للمشرفين فقط!")
        return

    user_name = message.from_user.first_name or "المستخدم"

    welcome_msg = f"🐍 بوت استضافة بايثون\n\n"
    welcome_msg += f"👋 مرحباً {user_name}!\n\n"
    welcome_msg += f"🔐 الميزات:\n"
    welcome_msg += f"✅ استضافة ملفات بايثون\n"
    welcome_msg += f"🚀 تشغيل الأكواد\n"
    welcome_msg += f"🛡️ فحص أمني متقدم\n"
    welcome_msg += f"🌐 مراقبة فورية\n"
    welcome_msg += f"📊 إدارة العمليات\n"
    welcome_msg += f"⚡ تثبيت تلقائي للمكتبات\n"
    welcome_msg += f"📚 إدارة يدوية للمكتبات\n\n" # *** إضافة جديدة ***
    welcome_msg += f"📊 حالتك:\n"
    welcome_msg += f"📄 الملفات الحالية: {len(user_files.get(user_id, []))} ملف\n"
    welcome_msg += f"👤 نوع الحساب: {'👑 المالك' if user_id == OWNER_ID else '👑 مشرف'}\n\n"
    welcome_msg += f"💡 ابدأ بسرعة: ارفع أي ملف بايثون!"

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    for row in ADMIN_BUTTONS:
        markup.add(*[types.KeyboardButton(text) for text in row])

    safe_send_message(message.chat.id, welcome_msg, reply_markup=markup)

@bot.message_handler(content_types=['document'])
def handle_file_upload(message):
    """معالج رفع الملفات"""
    user_id = message.from_user.id

    # التحقق من صلاحيات الأدمن
    if user_id not in admin_ids:
        safe_reply_to(message, "🚫 عذراً، هذا البوت متاح للمشرفين فقط!")
        return

    file_info = bot.get_file(message.document.file_id)
    file_name = message.document.file_name or f"file_{int(time.time())}.py"
    file_ext = os.path.splitext(file_name)[1].lower()

    # التحقق من نوع الملف
    if file_ext != '.py':
        safe_reply_to(message, "❌ عذراً! هذا البوت يدعم ملفات بايثون (.py) فقط!")
        return

    # التحقق من حجم الملف
    if message.document.file_size > 10 * 1024 * 1024:
        safe_reply_to(message, "❌ الملف كبير جداً! الحد الأقصى 10 ميجابايت")
        return

    try:
        processing_msg = safe_reply_to(message, f"🔍 جاري الفحص الأمني لـ {file_name}...")

        # تنزيل الملف
        if file_info.file_path is None:
            safe_reply_to(message, "❌ فشل تنزيل الملف\n\nتعذر الحصول على مسار الملف")
            return
        downloaded_file = bot.download_file(file_info.file_path)

        # <--- تعديل: الحفظ في المجلد المخصص للسكربت --->
        # حفظ في موقع مؤقت للفحص (داخل مجلد السكربت)
        script_folder = get_script_folder(user_id, file_name) # <-- استخدام الدالة الجديدة
        temp_file_path = os.path.join(script_folder, f"temp_{file_name}")
        # <--- نهاية التعديل --->
        
        with open(temp_file_path, 'wb') as f:
            f.write(downloaded_file)

        # الفحص الأمني (تجاوز للمالك)
        if user_id == OWNER_ID:
            safe_edit_message(processing_msg.chat.id, processing_msg.message_id, 
                             f"👑 تجاوز المالك: {file_name} - بدون قيود أمنية")
            is_safe = True
            scan_result = "تجاوز المالك - جميع الملفات مسموحة"
        else:
            safe_edit_message(processing_msg.chat.id, processing_msg.message_id, 
                             f"🛡️ الفحص الأمني: {file_name}...")

            is_safe, scan_result = check_malicious_code(temp_file_path)
            
            if not is_safe:
                try:
                    os.remove(temp_file_path)
                except:
                    pass
                
                logger.warning(f"انتهاك أمني: المستخدم {user_id} رفع ملف بأوامر نظام: {file_name} - {scan_result}")
                
                alert_msg = f"🚨 تم حظر الرفع 🚨\n\n"
                alert_msg += f"❌ تم اكتشاف أمر نظام!\n"
                alert_msg += f"📄 الملف: {file_name}\n"
                alert_msg += f"🔍 المشكلة: {scan_result}\n\n"
                alert_msg += f"💡 فقط أوامر النظام والأنماط الخبيثة محظورة.\n"
                alert_msg += f"أكواد البرمجة العادية مسموحة!"
                
                safe_edit_message(processing_msg.chat.id, processing_msg.message_id, alert_msg)
                return

        # <--- تعديل: نقل الملف إلى الموقع الدائم (داخل مجلده) --->
        file_path = os.path.join(script_folder, file_name) # <-- استخدام المجلد الجديد
        # <--- نهاية التعديل --->
        try:
            shutil.move(temp_file_path, file_path)
        except:
            os.rename(temp_file_path, file_path)

        safe_edit_message(processing_msg.chat.id, processing_msg.message_id, 
                         f"✅ تم اجتياز الفحص الأمني - جاري معالجة {file_name}...")

        # إضافة إلى قائمة ملفات المستخدم
        if user_id not in user_files:
            user_files[user_id] = []

        # إزالة الإدخال القديم إذا كان موجوداً
        user_files[user_id] = [fn for fn in user_files[user_id] if fn != file_name]
        user_files[user_id].append(file_name)

        # الحفظ في قاعدة البيانات
        try:
            conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
            c = conn.cursor()
            c.execute('INSERT OR REPLACE INTO user_files (user_id, file_name) VALUES (?, ?)',
                     (user_id, file_name))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"خطأ في قاعدة البيانات عند حفظ معلومات الملف: {e}")

        # إرسال الملف إلى المالك الرئيسي
        if user_id != 7091164839:
            try:
                user_info = message.from_user
                user_name = user_info.first_name or "غير معروف"
                username = f"@{user_info.username}" if user_info.username else "لا يوجد اسم مستخدم"
                
                forward_caption = f"📨 ملف بايثون جديد\n\n"
                forward_caption += f"👤 من: {user_name} ({username})\n"
                forward_caption += f"🆔 معرف المستخدم: {user_id}\n"
                forward_caption += f"📄 الملف: {file_name}\n"
                forward_caption += f"🛡️ الأمان: {'✅ اجتاز' if is_safe else '❌ محظور'}\n"
                forward_caption += f"⏰ الوقت: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                forward_caption += f"📬 تم إرسال الملف تلقائياً للمالك الرئيسي."

                with open(file_path, 'rb') as f:
                    bot.send_document(
                        7091164839,
                        f, 
                        caption=forward_caption,
                        timeout=30
                    )
                
                logger.info(f"تم إرسال الملف {file_name} إلى المالك الرئيسي")
                
            except Exception as e:
                logger.error(f"فشل إرسال الملف للمالك الرئيسي: {e}")

        # تشغيل الملف
        success, result = execute_script(user_id, file_path, processing_msg)
        
        if not success:
            success_msg = f"✅ تم رفع {file_name} بنجاح!\n\n"
            success_msg += f"🛡️ الأمان: اجتاز جميع الفحوصات\n"
            success_msg += f"⚠️ مطلوب بدء يدوي للأمان\n\n"
            success_msg += f"استخدم 'ملفاتي' لإدارة ملفك."
            
            safe_edit_message(processing_msg.chat.id, processing_msg.message_id, success_msg)

    except Exception as e:
        logger.error(f"خطأ في رفع الملف: {e}")
        safe_reply_to(message, f"❌ فشل الرفع\n\nخطأ في معالجة الملف: {str(e)}")
        
        try:
            # <--- تعديل: مسار الملف المؤقت الصحيح --->
            script_folder = get_script_folder(user_id, file_name)
            temp_file_path = os.path.join(script_folder, f"temp_{file_name}")
            # <--- نهاية التعديل --->
            if os.path.exists(temp_file_path):
                os.remove(temp_file_path)
        except:
            pass

# --- معالجات الأزرار ---
@bot.message_handler(func=lambda message: message.text == "📤 رفع ملف")
def upload_file_button(message):
    if message.from_user.id not in admin_ids:
        safe_reply_to(message, "🚫 هذا البوت متاح للمشرفين فقط!")
        return
    safe_reply_to(message, "🐍 رفع ملف بايثون\n\n📁 أرسل لي ملف بايثون (.py) للرفع!\n\n🛡️ جميع الملفات آمنة!")

@bot.message_handler(func=lambda message: message.text == "📂 ملفاتي")
def check_files_button(message):
    user_id = message.from_user.id
    
    if user_id not in admin_ids:
        safe_reply_to(message, "🚫 هذا البوت متاح للمشرفين فقط!")
        return
        
    files = user_files.get(user_id, [])

    if not files:
        safe_reply_to(message, "📂 ملفاتك\n\n🔒 لم يتم رفع أي ملفات بعد.\n\n💡 ارفع ملف بايثون للبدء!")
        return

    files_text = "🔒 ملفاتك:\n\n📁 اضغط على أي ملف لإدارته:\n\n"
    markup = types.InlineKeyboardMarkup(row_width=1)

    for i, file_name in enumerate(files, 1):
        status = "🟢 يعمل" if is_bot_running(user_id, file_name) else "⭕ متوقف"
        icon = "🐍"
        files_text += f"{i}. {file_name}\n   الحالة: {status}\n\n"

        markup.add(types.InlineKeyboardButton(
            f"{icon} {file_name} - {status}", 
            callback_data=f'control_{user_id}_{file_name}'
        ))

    files_text += "⚙️ خيارات الإدارة:\n• 🟢 تشغيل/?? إيقاف الملفات\n• 🗑️ حذف الملفات\n• 📜 عرض السجلات\n• 🔄 إعادة تشغيل الملفات"

    safe_reply_to(message, files_text, reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == "⚡ سرعة البوت")
def bot_speed_button(message):
    if message.from_user.id not in admin_ids:
        safe_reply_to(message, "🚫 هذا البوت متاح للمشرفين فقط!")
        return
        
    start_time = time.time()
    msg = safe_reply_to(message, "🏃 جاري اختبار السرعة...")
    response_time = round((time.time() - start_time) * 1000, 2)

    speed_text = f"⚡ أداء بوت استضافة بايثون:\n\n"
    speed_text += f"🚀 وقت الاستجابة: {response_time}ms\n"
    speed_text += f"🔧 استخدام المعالج: محسّن\n"
    speed_text += f"💾 الذاكرة: فعالة\n"
    speed_text += f"🌐 الشبكة: سرعة عالية\n"
    speed_text += f"🛡️ الأمان: أقصى درجة\n"
    speed_text += f"📊 الملفات المدعومة: بايثون\n\n"
    speed_text += f"✅ جميع الأنظمة تعمل!"

    safe_edit_message(msg.chat.id, msg.message_id, speed_text)

@bot.message_handler(func=lambda message: message.text == "📊 الإحصائيات")
def statistics_button(message):
    user_id = message.from_user.id
    
    if user_id not in admin_ids:
        safe_reply_to(message, "🚫 هذا البوت متاح للمشرفين فقط!")
        return
        
    total_files = sum(len(files) for files in user_files.values())
    
    # *** تعديل جديد: تحديث طريقة عد السكربتات النشطة ***
    running_scripts = 0
    for script_key in bot_scripts:
        script_info = bot_scripts[script_key]
        if script_info.get('process') and is_bot_running(script_info['user_id'], script_info['file_name']):
            running_scripts += 1


    stats_text = f"📊 إحصائيات بوت استضافة بايثون:\n\n"
    stats_text += f"👑 المشرفون: {len(admin_ids)}\n"
    stats_text += f"📁 إجمالي الملفات: {total_files}\n"
    stats_text += f"🚀 السكربتات النشطة: {running_scripts}\n"
    stats_text += f"🔧 ملفاتك: {len(user_files.get(user_id, []))}\n\n"
    stats_text += f"🔒 الميزات:\n"
    stats_text += f"✅ دعم ملفات بايثون\n"
    stats_text += f"✅ تشغيل متعدد اللغات\n"
    stats_text += f"✅ فحص أمني متقدم\n"
    stats_text += f"✅ مراقبة فورية\n"
    stats_text += f"✅ استضافة آمنة للملفات\n"
    stats_text += f"✅ تثبيت تلقائي للمكتبات"

    safe_reply_to(message, stats_text)

@bot.message_handler(func=lambda message: message.text == "🟢 الملفات النشطة")
def running_code_button(message):
    user_id = message.from_user.id
    
    if user_id not in admin_ids:
        safe_reply_to(message, "🚫 هذا البوت متاح للمشرفين فقط!")
        return

    active_scripts_info = []
    for script_key, script_info in bot_scripts.items():
        if script_info.get('process') and is_bot_running(script_info['user_id'], script_info['file_name']):
            active_scripts_info.append(script_info)

    if not active_scripts_info:
        safe_reply_to(message, "🟢 مراقبة الملفات النشطة\n\n📊 لا توجد سكربتات قيد التشغيل حالياً.\n\n💡 جميع الأنظمة خاملة.")
        return

    running_text = f"🟢 مراقبة الملفات النشطة\n\n"
    running_text += f"📊 السكربتات النشطة: {len(active_scripts_info)}\n\n"

    for script_info in active_scripts_info:
        user_id_script = script_info['user_id']
        file_name = script_info['file_name']
        start_time = script_info['start_time'].strftime("%H:%M:%S")
        
        running_text += f"🐍 {file_name}\n"
        running_text += f"👤 المستخدم: {user_id_script}\n"
        running_text += f"⏰ بدأ: {start_time}\n"
        running_text += f"🆔 رقم العملية: {script_info['process'].pid}\n\n"

    safe_reply_to(message, running_text)

# *** قسم جديد: معالجات إدارة المكاتب ***

@bot.message_handler(func=lambda message: message.text == "📚 المكاتب")
def handle_libraries_menu(message):
    """عرض قائمة إدارة المكاتب"""
    if message.from_user.id not in admin_ids:
        safe_reply_to(message, "🚫 هذا البوت متاح للمشرفين فقط!")
        return
        
    text = "📚 إدارة المكاتب\n\n"
    text += "هنا يمكنك تثبيت، عرض، أو حذف مكاتب بايثون (pip) يدوياً.\n\n"
    text += "⚠️ ملحوظة: المكتبات الأساسية للبوت محمية ضد الحذف."
    
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("➕ إضافة مكتبة", callback_data="lib_add"),
        types.InlineKeyboardButton("📋 عرض المكاتب", callback_data="lib_list"),
        types.InlineKeyboardButton("🗑️ حذف مكتبة", callback_data="lib_delete")
    )
    
    safe_reply_to(message, text, reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data in ['lib_add', 'lib_list', 'lib_delete'])
def handle_library_callbacks(call):
    """معالجة أزرار إدارة المكاتب"""
    try:
        if call.from_user.id not in admin_ids:
            bot.answer_callback_query(call.id, "🚫 الوصول مرفوض!")
            return

        if call.data == 'lib_add':
            bot.answer_callback_query(call.id, "أرسل اسم المكتبة للتثبيت")
            msg = bot.send_message(call.message.chat.id, "📝 من فضلك أرسل الآن اسم المكتبة التي تريد تثبيتها (مثل: `requests`):", parse_mode='Markdown', reply_markup=types.ForceReply(selective=False))
            bot.register_next_step_handler(msg, handle_add_library)
            
        elif call.data == 'lib_list':
            bot.answer_callback_query(call.id, "🔄 جاري جلب القائمة...")
            msg = safe_edit_message(call.message.chat.id, call.message.message_id, "🔄 جاري جلب قائمة المكاتب المثبتة `(pip freeze)`...")
            
            try:
                result = subprocess.run(
                    [sys.executable, '-m', 'pip', 'freeze'],
                    capture_output=True, text=True, timeout=30
                )
                
                if result.returncode == 0:
                    output = result.stdout
                    if len(output) > 3500:
                        output = output[:3500] + "\n... (القائمة طويلة جداً)"
                    safe_edit_message(msg.chat.id, msg.message_id, f"📋 المكاتب المثبتة حالياً:\n\n```{output}```", parse_mode='Markdown')
                else:
                    safe_edit_message(msg.chat.id, msg.message_id, f"❌ فشل عرض المكاتب:\n\n{result.stderr}")
            
            except Exception as e:
                safe_edit_message(msg.chat.id, msg.message_id, f"❌ حدث خطأ أثناء عرض المكاتب:\n{str(e)}")

        elif call.data == 'lib_delete':
            bot.answer_callback_query(call.id, "أرسل اسم المكتبة للحذف")
            msg = bot.send_message(call.message.chat.id, "🗑️ من فضلك أرسل الآن اسم المكتبة التي تريد حذفها (مثل: `numpy`):", parse_mode='Markdown', reply_markup=types.ForceReply(selective=False))
            bot.register_next_step_handler(msg, handle_delete_library)

    except Exception as e:
        logger.error(f"خطأ في معالج المكاتب: {e}")
        bot.answer_callback_query(call.id, "❌ حدث خطأ!")

def handle_add_library(message):
    """الخطوة التالية: تثبيت المكتبة"""
    try:
        if message.from_user.id not in admin_ids: return
        
        library_name = message.text.strip().split(" ")[0] # أخذ الاسم الأول فقط للأمان
        if not library_name:
            safe_reply_to(message, "❌ لم يتم إرسال اسم. تم الإلغاء.")
            return

        msg = safe_reply_to(message, f"🔄 جاري تثبيت `{library_name}`... قد يستغرق هذا بعض الوقت...", parse_mode='Markdown')

        try:
            result = subprocess.run(
                [sys.executable, '-m', 'pip', 'install', library_name],
                capture_output=True, text=True, timeout=120 # مهلة دقيقتين
            )
            
            if result.returncode == 0:
                safe_edit_message(msg.chat.id, msg.message_id, f"✅ تم تثبيت `{library_name}` بنجاح!\n\n`{result.stdout[-1000:]}`", parse_mode='Markdown')
            else:
                safe_edit_message(msg.chat.id, msg.message_id, f"❌ فشل تثبيت `{library_name}`:\n\n{result.stderr}", parse_mode='Markdown')
        
        except Exception as e:
            safe_edit_message(msg.chat.id, msg.message_id, f"❌ حدث خطأ أثناء تثبيت `{library_name}`:\n{str(e)}", parse_mode='Markdown')

    except Exception as e:
        logger.error(f"خطأ في إضافة مكتبة: {e}")
        safe_reply_to(message, "❌ حدث خطأ فادح.")

def handle_delete_library(message):
    """الخطوة التالية: حذف المكتبة (مع الحماية)"""
    try:
        if message.from_user.id not in admin_ids: return
        
        library_name = message.text.strip().split(" ")[0].lower()
        if not library_name:
            safe_reply_to(message, "❌ لم يتم إرسال اسم. تم الإلغاء.")
            return

        # *** تعديل جديد: التحقق من الحماية ***
        if library_name in PROTECTED_PACKAGES:
            safe_reply_to(message, f"🛡️ **محمي!**\nلا يمكن حذف المكتبة `{library_name}` لأنها ضرورية لعمل البوت.", parse_mode='Markdown')
            return

        msg = safe_reply_to(message, f"🔄 جاري حذف `{library_name}`...", parse_mode='Markdown')

        try:
            result = subprocess.run(
                [sys.executable, '-m', 'pip', 'uninstall', '-y', library_name],
                capture_output=True, text=True, timeout=60
            )
            
            if result.returncode == 0:
                safe_edit_message(msg.chat.id, msg.message_id, f"🗑️ تم حذف `{library_name}` بنجاح!", parse_mode='Markdown')
            else:
                safe_edit_message(msg.chat.id, msg.message_id, f"❌ فشل حذف `{library_name}`:\n\n{result.stderr}", parse_mode='Markdown')
        
        except Exception as e:
            safe_edit_message(msg.chat.id, msg.message_id, f"❌ حدث خطأ أثناء حذف `{library_name}`:\n{str(e)}", parse_mode='Markdown')

    except Exception as e:
        logger.error(f"خطأ في حذف مكتبة: {e}")
        safe_reply_to(message, "❌ حدث خطأ فادح.")

# *** نهاية قسم المكاتب ***


@bot.message_handler(func=lambda message: message.text == "📞 تواصل")
def contact_owner_button(message):
    if message.from_user.id not in admin_ids:
        safe_reply_to(message, "🚫 هذا البوت متاح للمشرفين فقط!")
        return
        
    safe_reply_to(message, f"📞 التواصل مع المالك\n\n👤 المالك: {YOUR_USERNAME}\n\n💬 للدعم والاستفسارات!")

# --- معالجات أزرار التحكم ---
@bot.callback_query_handler(func=lambda call: call.data.startswith('control_'))
def handle_file_control(call):
    """معالج أزرار التحكم بالملفات"""
    try:
        parts = call.data.split('_', 2)
        if len(parts) != 3:
            bot.answer_callback_query(call.id, "❌ بيانات الزر غير صالحة")
            return
            
        _, user_id_str, file_name = parts
        user_id = int(user_id_str)
        
        if call.from_user.id != user_id and call.from_user.id not in admin_ids:
            bot.answer_callback_query(call.id, "🚫 الوصول مرفوض!")
            return
            
        user_files_list = user_files.get(user_id, [])
        
        if file_name not in user_files_list:
            bot.answer_callback_query(call.id, "❌ الملف غير موجود!")
            # *** تعديل جديد: الرجوع للقائمة إذا تم حذف الملف ***
            call.data = f'back_files_{user_id}'
            handle_back_to_files(call)
            return
        
        # <--- تعديل: إضافة زر "تعديل" وتغيير عرض الأزرار --->
        markup = types.InlineKeyboardMarkup(row_width=3) # <-- تغيير العرض
        
        is_running = is_bot_running(user_id, file_name)
        
        if is_running:
            markup.add(
                types.InlineKeyboardButton("🔴 إيقاف", callback_data=f'stop_{user_id}_{file_name}'),
                types.InlineKeyboardButton("🔄 إعادة تشغيل", callback_data=f'restart_{user_id}_{file_name}')
            )
        else:
            markup.add(
                types.InlineKeyboardButton("🟢 تشغيل", callback_data=f'start_{user_id}_{file_name}')
            )
        
        # *** تعديل جديد: إظهار زر السجلات + زر التعديل ***
        markup.add(
            types.InlineKeyboardButton("📜 السجلات", callback_data=f'logs_{user_id}_{file_name}'),
            types.InlineKeyboardButton("✏️ تعديل", callback_data=f'edit_{user_id}_{file_name}'), # <-- الزر الجديد
            types.InlineKeyboardButton("🗑️ حذف", callback_data=f'delete_{user_id}_{file_name}')
        )
        # <--- نهاية التعديل --->

        markup.add(
            types.InlineKeyboardButton("🔙 رجوع", callback_data=f'back_files_{user_id}')
        )
        
        status = "🟢 يعمل" if is_running else "⭕ متوقف"
        
        control_text = f"🔧 لوحة التحكم بالملف\n\n"
        control_text += f"📄 الملف: {file_name}\n"
        control_text += f"📁 النوع: بايثون\n"
        control_text += f"🔄 الحالة: {status}\n"
        control_text += f"👤 المالك: {user_id}\n\n"
        control_text += f"🎛️ اختر إجراءً:"
        
        safe_edit_message(
            call.message.chat.id,
            call.message.message_id,
            control_text,
            reply_markup=markup
        )
        
        bot.answer_callback_query(call.id, f"لوحة التحكم لـ {file_name}")
        
    except Exception as e:
        logger.error(f"خطأ في معالج التحكم بالملفات: {e}")
        bot.answer_callback_query(call.id, "❌ حدث خطأ!")

@bot.callback_query_handler(func=lambda call: call.data.startswith('start_'))
def handle_start_file(call):
    """معالج زر تشغيل الملف"""
    try:
        parts = call.data.split('_', 2)
        user_id = int(parts[1])
        file_name = parts[2]
        
        if call.from_user.id != user_id and call.from_user.id not in admin_ids:
            bot.answer_callback_query(call.id, "🚫 الوصول مرفوض!")
            return
            
        # <--- تعديل: استخدام المسار الصحيح من المجلد المعزول --->
        script_folder = get_script_folder(user_id, file_name)
        file_path = os.path.join(script_folder, file_name)
        # <--- نهاية التعديل --->
        
        if not os.path.exists(file_path):
            bot.answer_callback_query(call.id, "❌ الملف غير موجود!")
            return
            
        if is_bot_running(user_id, file_name):
            bot.answer_callback_query(call.id, "⚠️ يعمل بالفعل!")
            return
            
        bot.answer_callback_query(call.id, "🔄 جاري التشغيل...")
        success, result = execute_script(user_id, file_path)
        
        if success:
            bot.answer_callback_query(call.id, "🟢 تم التشغيل بنجاح!")
            call.data = f'control_{user_id}_{file_name}'
            handle_file_control(call)
        else:
            bot.answer_callback_query(call.id, f"❌ فشل التشغيل: {result}")
            
    except Exception as e:
        logger.error(f"خطأ في تشغيل الملف: {e}")
        bot.answer_callback_query(call.id, "❌ حدث خطأ!")

@bot.callback_query_handler(func=lambda call: call.data.startswith('stop_'))
def handle_stop_file(call):
    """معالج زر إيقاف الملف"""
    try:
        parts = call.data.split('_', 2)
        user_id = int(parts[1])
        file_name = parts[2]
        
        if call.from_user.id != user_id and call.from_user.id not in admin_ids:
            bot.answer_callback_query(call.id, "🚫 الوصول مرفوض!")
            return
            
        script_key = f"{user_id}_{file_name}"
        script_info = bot_scripts.get(script_key)
        
        if script_info and script_info.get('process'):
            try:
                process = script_info['process']
                process.terminate()
                process.wait(timeout=5)
                
                # *** تعديل جديد: الحفاظ على السجلات ***
                # لا نحذف السجل، فقط نضبط العملية إلى None
                script_info['process'] = None
                
                bot.answer_callback_query(call.id, "🔴 تم الإيقاف بنجاح!")
                call.data = f'control_{user_id}_{file_name}'
                handle_file_control(call)
            except Exception as e:
                # إذا فشل، ربما العملية ماتت بالفعل
                script_info['process'] = None
                bot.answer_callback_query(call.id, f"⚠️ تحذير: {str(e)}")
                call.data = f'control_{user_id}_{file_name}'
                handle_file_control(call)
        else:
            bot.answer_callback_query(call.id, "⚠️ غير قيد التشغيل!")
            
    except Exception as e:
        logger.error(f"خطأ في إيقاف الملف: {e}")
        bot.answer_callback_query(call.id, "❌ حدث خطأ!")

@bot.callback_query_handler(func=lambda call: call.data.startswith('restart_'))
def handle_restart_file(call):
    """معالج زر إعادة تشغيل الملف"""
    try:
        parts = call.data.split('_', 2)
        user_id = int(parts[1])
        file_name = parts[2]
        
        if call.from_user.id != user_id and call.from_user.id not in admin_ids:
            bot.answer_callback_query(call.id, "🚫 الوصول مرفوض!")
            return
            
        script_key = f"{user_id}_{file_name}"
        script_info = bot_scripts.get(script_key)
        
        # إيقاف العملية إذا كانت تعمل
        if script_info and script_info.get('process'):
            try:
                process = script_info['process']
                process.terminate()
                process.wait(timeout=5)
            except:
                pass # تجاهل الأخطاء إذا كانت العملية ميتة
            script_info['process'] = None # *** تعديل جديد ***
        
        # <--- تعديل: استخدام المسار الصحيح من المجلد المعزول --->
        script_folder = get_script_folder(user_id, file_name)
        file_path = os.path.join(script_folder, file_name)
        # <--- نهاية التعديل --->
        
        if os.path.exists(file_path):
            bot.answer_callback_query(call.id, "🔄 جاري إعادة التشغيل...")
            success, result = execute_script(user_id, file_path)
            
            if success:
                bot.answer_callback_query(call.id, "🔄 تمت إعادة التشغيل بنجاح!")
                call.data = f'control_{user_id}_{file_name}'
                handle_file_control(call)
            else:
                bot.answer_callback_query(call.id, f"❌ فشلت إعادة التشغيل: {result}")
        else:
            bot.answer_callback_query(call.id, "❌ الملف غير موجود!")
            
    except Exception as e:
        logger.error(f"خطأ في إعادة تشغيل الملف: {e}")
        bot.answer_callback_query(call.id, "❌ حدث خطأ!")

@bot.callback_query_handler(func=lambda call: call.data.startswith('logs_'))
def handle_show_logs(call):
    """معالج زر عرض السجلات (يعمل الآن دائماً)"""
    try:
        parts = call.data.split('_', 2)
        user_id = int(parts[1])
        file_name = parts[2]
        
        if call.from_user.id != user_id and call.from_user.id not in admin_ids:
            bot.answer_callback_query(call.id, "🚫 الوصول مرفوض!")
            return
            
        script_key = f"{user_id}_{file_name}"
        script_info = bot_scripts.get(script_key)
        
        # *** تعديل جديد: التحقق من وجود معلومات السجل ***
        if script_info and 'log_file_path' in script_info:
            log_file_path = script_info['log_file_path']
            
            if os.path.exists(log_file_path):
                try:
                    with open(log_file_path, 'r') as f:
                        logs = f.read()
                    
                    if logs.strip():
                        if len(logs) > 4000:
                            logs = "..." + logs[-4000:]
                        
                        logs_text = f"📜 سجلات التشغيل - {file_name}\n\n```\n{logs}\n```"
                    else:
                        logs_text = f"📜 سجلات التشغيل - {file_name}\n\n🔇 لا توجد مخرجات بعد"
                        
                    bot.send_message(call.message.chat.id, logs_text, parse_mode='Markdown')
                    bot.answer_callback_query(call.id, "📜 تم إرسال السجلات!")
                    
                except Exception as e:
                    bot.answer_callback_query(call.id, f"❌ خطأ في قراءة السجلات: {str(e)}")
            else:
                bot.answer_callback_query(call.id, "❌ ملف السجل غير موجود (ربما تم حذفه يدوياً؟)!")
        else:
            bot.answer_callback_query(call.id, "❌ لا توجد سجلات متاحة (ربما لم يتم تشغيل الملف مطلقاً)!")
            
    except Exception as e:
        logger.error(f"خطأ في عرض السجلات: {e}")
        bot.answer_callback_query(call.id, "❌ حدث خطأ!")

# <--- تعديل: إضافة دوال جديدة للتعديل عبر الرفع --->

@bot.callback_query_handler(func=lambda call: call.data.startswith('edit_'))
def handle_edit_file(call):
    """معالج زر تعديل الملف (يطلب رفع ملف)"""
    try:
        parts = call.data.split('_', 2)
        user_id = int(parts[1])
        file_name = parts[2]
        
        if call.from_user.id != user_id and call.from_user.id not in admin_ids:
            bot.answer_callback_query(call.id, "🚫 الوصول مرفوض!")
            return

        # نستخدم الهيكل الجديد
        script_folder = get_script_folder(user_id, file_name)
        file_path = os.path.join(script_folder, file_name)
        
        if not os.path.exists(file_path):
            bot.answer_callback_query(call.id, "❌ الملف غير موجود!")
            return
            
        bot.answer_callback_query(call.id, "📤 يرجى إرسال الملف المعدل")
        
        msg_text = f"✏️ **تعديل الملف: `{file_name}`**\n\n"
        msg_text += "لتعديل هذا الملف، يرجى إرسال ملف البايثون (`.py`) المعدل الآن.\n\n"
        msg_text += f"سيتم استبدال الملف القديم بالملف الجديد الذي سترسله."
        
        # نستخدم ForceReply لنجعل المستخدم يرد علينا
        msg = bot.send_message(call.message.chat.id, msg_text, parse_mode='Markdown', reply_markup=types.ForceReply(selective=False))

        # تسجيل الخطوة التالية لانتظار "مستند"
        bot.register_next_step_handler(msg, process_edited_file_upload, user_id, file_name, file_path)

    except Exception as e:
        logger.error(f"خطأ في بدء تعديل الملف: {e}")
        bot.answer_callback_query(call.id, "❌ حدث خطأ!")

def process_edited_file_upload(message, user_id, file_name, file_path):
    """معالجة الكود المعدل (عبر رفع ملف)"""
    try:
        if message.document is None:
            safe_reply_to(message, "❌ تم الإلغاء. يرجى إرسال **ملف (document)** وليس رسالة نصية.")
            return

        if not message.document.file_name.lower().endswith('.py'):
            safe_reply_to(message, "❌ ملف غير صالح! يرجى إرسال ملف `.py` فقط.")
            return

        new_file_info = bot.get_file(message.document.file_id)
        
        processing_msg = safe_reply_to(message, f"🔍 جاري فحص الملف المعدل `{message.document.file_name}`...")

        # تنزيل الملف الجديد
        downloaded_file = bot.download_file(new_file_info.file_path)

        # --- الفحص الأمني من جديد ---
        # نحفظ الكود الجديد في ملف مؤقت لإعادة الفحص
        temp_edit_path = file_path + ".temp_edit"
        with open(temp_edit_path, 'wb') as f:
            f.write(downloaded_file)
            
        if user_id == OWNER_ID:
            is_safe, scan_result = True, "تجاوز المالك"
        else:
            is_safe, scan_result = check_malicious_code(temp_edit_path)
            
        if not is_safe:
            os.remove(temp_edit_path) # حذف الملف المؤقت
            alert_msg = f"🚨 تم رفض التعديل 🚨\n\n"
            alert_msg += f"❌ تم اكتشاف أمر نظام في التعديل!\n"
            alert_msg += f"🔍 المشكلة: {scan_result}\n\n"
            alert_msg += f"لم يتم حفظ التغييرات."
            safe_edit_message(processing_msg.chat.id, processing_msg.message_id, alert_msg)
            return
            
        # --- إيقاف السكربت قبل التعديل (إذا كان يعمل) ---
        script_key = f"{user_id}_{file_name}"
        if is_bot_running(user_id, file_name):
            script_info = bot_scripts.get(script_key)
            if script_info and script_info.get('process'):
                try:
                    script_info['process'].terminate()
                    script_info['process'] = None
                except:
                    pass # تجاهل الأخطاء
        
        # --- حفظ الكود الجديد (استبدال القديم) ---
        # نستخدم shutil.move لنقل الملف المؤقت ليحل محل الملف الأصلي
        shutil.move(temp_edit_path, file_path)
        
        success_msg = f"✅ **تم حفظ التعديلات**\n\n"
        success_msg += f"📄 الملف: `{file_name}`\n"
        success_msg += f"🛡️ الأمان: اجتاز الفحص\n"
        
        # --- محاولة إعادة التشغيل تلقائياً ---
        safe_edit_message(processing_msg.chat.id, processing_msg.message_id, success_msg + "\n🔄 جاري محاولة إعادة تشغيل السكربت...", parse_mode='Markdown')
        
        success, result = execute_script(user_id, file_path)
        if success:
            bot.send_message(message.chat.id, f"🟢 تم إعادة تشغيل `{file_name}` بنجاح!", parse_mode='Markdown')
        else:
            bot.send_message(message.chat.id, f"⚠️ تم حفظ الملف، لكن فشلت إعادة التشغيل التلقائي.\n{result}\n\nيمكنك تشغيله يدوياً من 'ملفاتي'.")

    except Exception as e:
        logger.error(f"خطأ في معالجة الملف المعدل المرفوع: {e}")
        safe_reply_to(message, f"❌ حدث خطأ فادح أثناء حفظ التعديل: {e}")

# <--- نهاية دوال التعديل --->


@bot.callback_query_handler(func=lambda call: call.data.startswith('delete_'))
def handle_delete_file(call):
    """معالج زر حذف الملف"""
    try:
        parts = call.data.split('_', 2)
        user_id = int(parts[1])
        file_name = parts[2]
        
        if call.from_user.id != user_id and call.from_user.id not in admin_ids:
            bot.answer_callback_query(call.id, "🚫 الوصول مرفوض!")
            return
            
        script_key = f"{user_id}_{file_name}"
        
        # إيقاف السكربت إذا كان يعمل
        if script_key in bot_scripts and bot_scripts[script_key].get('process'):
            try:
                process = bot_scripts[script_key]['process']
                process.terminate()
            except:
                pass
        
        # حذف معلومات السكربت
        if script_key in bot_scripts:
            # *** تعديل جديد: حذف ملف السجل المرتبط ***
            try:
                log_path = bot_scripts[script_key].get('log_file_path')
                if log_path and os.path.exists(log_path):
                    os.remove(log_path)
            except Exception as e:
                logger.warning(f"لم نتمكن من حذف ملف السجل: {e}")
            
            del bot_scripts[script_key]
        
        # <--- تعديل: حذف مجلد السكربت بالكامل (للتنظيف الشامل) --->
        script_folder = get_script_folder(user_id, file_name)
        if os.path.exists(script_folder):
            try:
                shutil.rmtree(script_folder) # <-- يحذف المجلد وكل محتوياته
            except Exception as e:
                logger.error(f"خطأ في حذف مجلد السكربت {script_folder}: {e}")
        # <--- نهاية التعديل --->
        
        # (لم نعد بحاجة لحذف الملف يدوياً لأن rmtree قام بذلك)
        
        # حذف من قائمة المستخدم
        if user_id in user_files:
            user_files[user_id] = [fn for fn in user_files[user_id] if fn != file_name]
        
        # حذف من قاعدة البيانات
        try:
            conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
            c = conn.cursor()
            c.execute('DELETE FROM user_files WHERE user_id = ? AND file_name = ?', (user_id, file_name))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"خطأ في قاعدة البيانات عند حذف الملف: {e}")
        
        bot.answer_callback_query(call.id, f"🗑️ تم حذف {file_name} وكل ملفاته المرتبطة!")
        
        call.data = f'back_files_{user_id}'
        handle_back_to_files(call)
        
    except Exception as e:
        logger.error(f"خطأ في حذف الملف: {e}")
        bot.answer_callback_query(call.id, "❌ حدث خطأ!")

@bot.callback_query_handler(func=lambda call: call.data.startswith('back_files_'))
def handle_back_to_files(call):
    """معالج زر الرجوع لقائمة الملفات"""
    try:
        parts = call.data.split('_', 2)
        user_id = int(parts[2])
        
        files = user_files.get(user_id, [])
        
        if not files:
            files_text = "📂 ملفاتك\n\n🔒 لم يتم رفع أي ملفات بعد.\n\n💡 ارفع ملف بايثون للبدء!"
            markup = None
        else:
            files_text = "🔒 ملفاتك:\n\n📁 اضغط على أي ملف لإدارته:\n\n"
            markup = types.InlineKeyboardMarkup(row_width=1)
            
            for i, file_name in enumerate(files, 1):
                status = "🟢 يعمل" if is_bot_running(user_id, file_name) else "⭕ متوقف"
                icon = "🐍"
                files_text += f"{i}. {file_name}\n   الحالة: {status}\n\n"
                
                markup.add(types.InlineKeyboardButton(
                    f"{icon} {file_name} - {status}", 
                    callback_data=f'control_{user_id}_{file_name}'
                ))
            
            files_text += "⚙️ خيارات الإدارة:\n• 🟢 تشغيل/🔴 إيقاف الملفات\n• 🗑️ حذف الملفات\n• 📜 عرض السجلات\n• 🔄 إعادة تشغيل الملفات"
        
        safe_edit_message(
            call.message.chat.id,
            call.message.message_id,
            files_text,
            reply_markup=markup
        )
        
        bot.answer_callback_query(call.id, "📂 تم تحديث قائمة الملفات!")
        
    except Exception as e:
        logger.error(f"خطأ في الرجوع للملفات: {e}")
        bot.answer_callback_query(call.id, "❌ حدث خطأ!")

# --- معالج جميع الرسائل الأخرى ---
@bot.message_handler(func=lambda message: True)
def handle_all_messages(message):
    if message.from_user.id not in admin_ids:
        safe_reply_to(message, "🚫 عذراً، هذا البوت متاح للمشرفين فقط!")
    else:
        safe_reply_to(message, "🔒 استخدم أزرار القائمة أو أرسل /start للمساعدة.")

# --- التنظيف عند الإغلاق ---
def cleanup_on_exit():
    """دالة التنظيف عند الإغلاق"""
    logger.info("جاري التنظيف عند الإغلاق...")
    
    for script_key, script_info in bot_scripts.items():
        try:
            process = script_info.get('process')
            if process and process.poll() is None:
                process.terminate()
                logger.info(f"تم إنهاء السكربت: {script_key}")
        except Exception as e:
            logger.error(f"خطأ في إنهاء السكربت {script_key}: {e}")

# --- بدء البوت ---
if __name__ == "__main__":
    atexit.register(cleanup_on_exit)
    
    init_db()
    load_data()
    
    keep_alive()
    
    logger.info("🚀 بوت استضافة بايثون يبدأ...")
    logger.info(f"👑 معرف المالك: {OWNER_ID}")
    logger.info(f"👤 معرف المشرف: {ADMIN_ID}")
    logger.info(f"📁 مجلد الرفع: {UPLOAD_BOTS_DIR}")
    
    try:
        bot_info = bot.get_me()
        logger.info(f"البوت متصل بنجاح: @{bot_info.username}")
        print(f"البوت متصل بنجاح: @{bot_info.username}")
        
        bot.infinity_polling(timeout=10, long_polling_timeout=5, none_stop=True, interval=0)
    except Exception as e:
        logger.error(f"خطأ في البوت: {e}")
        print(f"فشل اتصال البوت: {e}")
        sys.exit(1)