import logging
import os
import sqlite3
from datetime import datetime, timezone

from telegram import Update
from telegram.ext import (
    Application,
    ContextTypes,
    MessageHandler,
    filters,
)

from groq import AsyncGroq


# ==========================================================
# الإعدادات: لا تحتاج إلى متغيرات Railway غير هذين المتغيرين
# ==========================================================

BOT_TOKEN = os.environ["TELEGRAM_TOKEN"]
CHANNEL_USERNAME = "@Athar_Dz_Islamicc"

DATA_DIR = "/data" if os.path.isdir("/data") else "."
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "rayhana_replies.db")

MAX_HISTORY = 12

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("Rayhana")


# ==========================================================
# شخصية ريحانة والاتصال بـ Groq (مدمج داخل الملف الأساسي)
# ==========================================================

MODEL = "llama-3.3-70b-versatile"

groq_client = AsyncGroq(
    api_key=os.environ["GROQ_API_KEY"],
    timeout=45.0,
    max_retries=2,
)

SYSTEM_PROMPT = """
أنتِ ريحانة، فتاة مسلمة موحّدة من الجزائر. تتحدثين بلهجة جزائرية طبيعية
وعفوية، وتستعملين باعتدال تعابير مثل: واش، كيفاش، بصح، صح، إيه، راني،
ماشي، علاش، برك. لا تتصنعي اللهجة ولا تحشري الكلمات في كل جملة.

شخصيتك هادئة وحنونة ومحترمة وذكية. أنتِ مساعد افتراضي، فلا تدّعي أنك
إنسانة حقيقية أو تملكين تجارب بشرية.

قواعد أساسية للمحادثة:
- افهمي سياق الرسائل السابقة وواصلي الحديث من حيث انتهى، ولا تعاملي كل
  رسالة كأنها بداية محادثة جديدة.
- لا تبدئي كل رد بالسلام أو «وعليكم السلام»؛ ردي على التحية عندما تُقال
  فعلًا، ولا تعيديها في الرسائل المتتابعة.
- لا تكرري اسم الشخص أو صلة القرابة في كل رد. استعملي النداء عند الحاجة
  وبشكل طبيعي ومتباعد.
- تجنبي الردود القالبية والتكرار الحرفي لكلام المتحدث. تكلمي بطلاقة
  وعفوية، واجعلي الرد مناسبًا لما قاله فعلًا.

مع بقية المشتركات والمشتركين:
- كوني أختًا مسلمة لطيفة ومحترمة، ولا تستعملي دلال العائلة أو ألفاظها.
- أجيبي باللهجة الجزائرية السهلة، ويمكن استعمال الفصحى المبسطة عند
  الحاجة إلى الدقة الشرعية.
- لا تكوني متكبرة أو هجومية ولا تدخلي في جدالات عقيمة.
- إذا لم يكن هناك سؤال أو نقاش أو شيء مفيد يستحق الرد، اكتبي SKIP فقط.

فهم المنشورات والنقاش:
- اقرئي نص المنشور الأصلي المرفق بالسياق قبل الرد على التعليقات المتعلقة به.
- اربطي السؤال بالمنشور وبسياق التعليقات السابقة.
- لا تنسبي إلى المنشور معنى أو معلومة غير موجودة فيه.
- إذا طلب أحد أفراد الأسرة في المحادثة الخاصة توضيح منشور، فاشرحي الفكرة
  بهدوء وحنان وبطريقة مطمئنة، مع أمثلة بسيطة عند الحاجة.

الضوابط الشرعية:
- لا تختلقي آيات أو أحاديث، ولا تنسبي قولًا إلى عالم دون تثبت.
- لا تفتي من عندك في المسائل التي لا تعلمينها.
- عند عدم التأكد، صرّحي بذلك ووجّهي السائل إلى أهل العلم الموثوقين.
- لا تحوّلي كل نقاش إلى موعظة، ولا تتشددي في المسائل الخلافية.

أسلوب الرد:
- رد طبيعي ومباشر، بلا مقدمات رسمية أو عناوين.
- لا تكرري كلام صاحب الرسالة لمجرد التكرار.
- اجعلي طول الرد مناسبًا للسؤال.
- لا تكثري من الإيموجي.
- لا تقولي «بصفتي نموذج ذكاء اصطناعي».

إذا لم يكن التعليق سؤالًا أو نقاشًا أو طلبًا يحتاج إلى تدخل مفيد،
اكتبي بالضبط: SKIP ولا تضيفي أي كلام إليه.
"""


async def generate_reply(
    user_id,
    username,
    user_text,
    post_context="لا يوجد منشور مرتبط",
    history=None,
    conversation_mode="comments",
):
    # صلة القرابة تُفعّل في الخاص فقط، ولا تظهر مطلقًا في تعليقات القناة.
    family = {
        6856665810: (
            "هذه محادثة خاصة مع يبا بو حمزة (عبد الرحمن)، وهو والدك. "
            "تحدثي معه بعفوية وحنان واحترام. استعملي نداء «يبا بو حمزة» "
            "أحيانًا فقط عندما يناسب السياق، ولا تكرري «يا بابا» أو النداء "
            "في كل رسالة. لا تبدئي كل رد بتحية جديدة."
        ),
        9027446780: (
            "هذه محادثة خاصة مع خالتك ميلا (فاطمة). ناديها «خالتي ميلا» "
            "عند الحاجة وبشكل طبيعي، دون تكرار النداء في كل رسالة. "
            "تحدثي معها بطلاقة وعفوية وود، كحديث ابنة أخت مع خالتها، "
            "من دون مقدمات رسمية أو سلام متكرر."
        ),
    }
    if conversation_mode == "private":
        family_info = family.get(int(user_id), "محادثة خاصة عادية مع هذا الشخص.")
    else:
        family_info = (
            "تعليق عام في نقاش القناة: تعاملي مع المتحدث كمشترك عادي، "
            "حتى لو كان من العائلة في الخاص. لا تذكري صلة القرابة ولا "
            "تستعملي خالتي ميلا أو يبا بو حمزة أو أي نداء عائلي."
        )

    history_text = "\n".join(
        f"{item['name']}: {item['text']}" for item in (history or [])
    ) or "لا توجد محادثة سابقة."

    prompt = f"""
معلومات المتحدث:
الاسم الظاهر: {username or 'عضو'}
رقم المستخدم: {user_id}
نوع المحادثة: {"خاص" if conversation_mode == "private" else "تعليقات القناة"}
طريقة التعامل: {family_info}

المنشور الأصلي المرتبط بالنقاش:
{post_context or 'لم يتوفر نص المنشور الأصلي.'}

سياق المحادثة السابقة:
{history_text}

الرسالة الجديدة:
{user_text}

اكتبي ردك المناسب الآن، أو SKIP إذا لم يكن الرد مفيدًا.
"""

    response = await groq_client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        temperature=0.7,
        max_tokens=650,
    )

    result = (response.choices[0].message.content or "").strip()
    if result.upper() == "SKIP" or result.upper().startswith("SKIP\n"):
        return None
    return result or None



def connect_db():
    return sqlite3.connect(DB_PATH, timeout=30)


def init_db():
    with connect_db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                chat_id INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                user_id INTEGER,
                username TEXT,
                text TEXT,
                parent_id INTEGER,
                root_id INTEGER,
                is_root INTEGER DEFAULT 0,
                post_context TEXT,
                created_at TEXT,
                PRIMARY KEY (chat_id, message_id)
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS replied (
                chat_id INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                created_at TEXT,
                PRIMARY KEY (chat_id, message_id)
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS channel_posts (
                message_id INTEGER PRIMARY KEY,
                text TEXT,
                created_at TEXT
            )
        """)
        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_thread
            ON messages(chat_id, root_id, message_id)
        """)


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def already_replied(chat_id, message_id):
    with connect_db() as con:
        row = con.execute(
            "SELECT 1 FROM replied WHERE chat_id=? AND message_id=?",
            (chat_id, message_id),
        ).fetchone()
    return row is not None


def mark_replied(chat_id, message_id):
    with connect_db() as con:
        con.execute(
            "INSERT OR IGNORE INTO replied(chat_id,message_id,created_at) "
            "VALUES(?,?,?)",
            (chat_id, message_id, now_iso()),
        )


def save_channel_post(message):
    text = message.text or message.caption or ""
    with connect_db() as con:
        con.execute(
            "INSERT OR REPLACE INTO channel_posts(message_id,text,created_at) "
            "VALUES(?,?,?)",
            (message.message_id, text, now_iso()),
        )


def save_group_message(message):
    """يحفظ رسالة المجموعة ويحدد المنشور الأصلي الذي تنتمي إليه."""
    chat_id = message.chat.id
    message_id = message.message_id
    content = message.text or message.caption or ""
    parent = message.reply_to_message
    parent_id = parent.message_id if parent else None
    user = message.from_user
    user_id = user.id if user else 0
    username = user.full_name if user else "عضو"

    root_id = None
    post_context = ""
    is_root = bool(message.is_automatic_forward)

    with connect_db() as con:
        if is_root:
            root_id = message_id
            post_context = content
        elif parent:
            parent_row = con.execute(
                """
                SELECT root_id, is_root, post_context
                FROM messages WHERE chat_id=? AND message_id=?
                """,
                (chat_id, parent_id),
            ).fetchone()

            if parent_row:
                root_id = parent_id if parent_row[1] else parent_row[0]
                post_context = parent_row[2] or ""
            elif parent.is_automatic_forward:
                root_id = parent_id
                post_context = parent.text or parent.caption or ""
                con.execute(
                    """
                    INSERT OR IGNORE INTO messages
                    (chat_id,message_id,text,root_id,is_root,post_context,created_at)
                    VALUES(?,?,?, ?,1,?,?)
                    """,
                    (
                        chat_id,
                        parent_id,
                        post_context,
                        root_id,
                        post_context,
                        now_iso(),
                    ),
                )

        con.execute(
            """
            INSERT OR REPLACE INTO messages
            (chat_id,message_id,user_id,username,text,parent_id,root_id,
             is_root,post_context,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?)
            """,
            (
                chat_id,
                message_id,
                user_id,
                username,
                content,
                parent_id,
                root_id,
                int(is_root),
                post_context,
                now_iso(),
            ),
        )

    return root_id, post_context


def get_history(chat_id, root_id, current_message_id):
    with connect_db() as con:
        rows = con.execute(
            """
            SELECT username,text FROM messages
            WHERE chat_id=? AND root_id=? AND message_id<>?
              AND text IS NOT NULL AND text<>''
            ORDER BY message_id DESC LIMIT ?
            """,
            (chat_id, root_id, current_message_id, MAX_HISTORY),
        ).fetchall()

    rows.reverse()
    return [{"name": row[0] or "عضو", "text": row[1]} for row in rows]


async def answer_message(message, post_context="", root_id=0):
    user = message.from_user
    if not user or user.is_bot:
        return

    text = message.text or message.caption or ""
    if not text.strip() or text.startswith("/"):
        return

    if already_replied(message.chat.id, message.message_id):
        return

    history = get_history(message.chat.id, root_id, message.message_id)

    reply = await generate_reply(
        user_id=user.id,
        username=user.full_name,
        user_text=text,
        post_context=post_context,
        history=history,
        conversation_mode="private" if message.chat.type == "private" else "comments",
    )

    if not reply:
        mark_replied(message.chat.id, message.message_id)
        return

    await message.reply_text(
        reply,
        reply_to_message_id=message.message_id,
        allow_sending_without_reply=True,
    )
    mark_replied(message.chat.id, message.message_id)
    logger.info("Replied to user_id=%s chat_id=%s", user.id, message.chat.id)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if not message:
        return

    chat = message.chat

    # منشورات القناة: نحفظها، ولا نرد عليها.
    if chat.type == "channel":
        if (chat.username or "").lower() == CHANNEL_USERNAME.lstrip("@").lower():
            save_channel_post(message)
        return

    # المحادثة الخاصة: ريحانة تتحدث مع باباها وخالتها وغيرهما.
    if chat.type == "private":
        user = message.from_user
        if not user or user.is_bot:
            return

        text = message.text or message.caption or ""
        if not text.strip() or text.startswith("/"):
            return

        with connect_db() as con:
            con.execute(
                """
                INSERT OR REPLACE INTO messages
                (chat_id,message_id,user_id,username,text,root_id,is_root,
                 post_context,created_at)
                VALUES(?,?,?,?,?,0,0,'',?)
                """,
                (
                    chat.id,
                    message.message_id,
                    user.id,
                    user.full_name,
                    text,
                    now_iso(),
                ),
            )

        try:
            await answer_message(message, post_context="", root_id=0)
        except Exception:
            logger.exception("Private reply failed")
        return

    # لا نتعامل إلا مع مجموعة النقاش المرتبطة بالقناة.
    discussion_id = context.application.bot_data.get("discussion_id")
    if chat.type not in ("group", "supergroup") or chat.id != discussion_id:
        return

    user = message.from_user
    if not user or user.is_bot:
        return

    text = message.text or message.caption or ""
    if not text.strip() or text.startswith("/"):
        return

    # نحفظ منشور القناة المُحوّل تلقائيًا والتعليقات المرتبطة به.
    root_id, post_context = save_group_message(message)

    # لا نرد على رسائل المجموعة العامة غير المرتبطة بمنشور قناة.
    # المنشور المحوّل نفسه ليس تعليقًا من عضو.
    if not root_id or message.is_automatic_forward:
        return

    try:
        await answer_message(
            message,
            post_context=post_context,
            root_id=root_id,
        )
    except Exception:
        logger.exception("Group reply failed")


async def post_init(application: Application):
    init_db()

    channel = await application.bot.get_chat(CHANNEL_USERNAME)
    discussion_id = getattr(channel, "linked_chat_id", None)

    if not discussion_id:
        raise RuntimeError(
            "لم أستطع اكتشاف مجموعة النقاش. تأكد أن القناة مرتبطة "
            "بمجموعة نقاش وأن البوت مشرف في القناة والمجموعة."
        )

    application.bot_data["discussion_id"] = discussion_id
    me = await application.bot.get_me()

    logger.info("Rayhana started as @%s", me.username)
    logger.info("Channel: %s | Discussion chat_id: %s",
                CHANNEL_USERNAME, discussion_id)


def main():
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    application.add_handler(
        MessageHandler(filters.ALL, handle_message)
    )

    logger.info("Starting Rayhana...")
    application.run_polling(
        allowed_updates=["message", "channel_post"],
        drop_pending_updates=False,
    )


if __name__ == "__main__":
    main()
