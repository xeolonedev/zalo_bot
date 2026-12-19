"""Constants for the Zalo Bot integration."""

DOMAIN = "zalo_bot"

# --- config entry data
CONF_BOT_TOKEN = "bot_token"
CONF_PLATFORM = "platform"
CONF_WEBHOOK_BASE_URL = "webhook_base_url"
CONF_WEBHOOK_ID = "webhook_id"  # tự sinh, lưu trong entry.data
CONF_WEBHOOK_SECRET = "webhook_secret"  # tự sinh, lưu trong entry.data

# --- subentry "allowed chat ID"
SUBENTRY_TYPE_ALLOWED_CHAT = "allowed_chat"
CONF_CHAT_ID = "chat_id"
CONF_NAME = "name"
CONF_ASSIST = "assist"  # trả lời tin nhắn bằng Assist / AI
CONF_ASSIST_USER_ID = "assist_user_id"  # chạy Assist dưới tài khoản HA này (bỏ trống = không gắn người dùng)
CONF_AGENT_ID = "agent_id"  # conversation agent (bỏ trống = agent mặc định)

# --- platform (cách bot làm việc), giống Telegram bot
PLATFORM_BROADCAST = "broadcast"  # chỉ gửi, không nhận
PLATFORM_POLLING = "polling"  # nhận bằng getUpdates
PLATFORM_WEBHOOKS = "webhooks"  # Zalo gọi vào HA

API_BASE_URL = "https://bot-api.zaloplatforms.com"
LONG_POLL_TIMEOUT = 30  # seconds, giữ kết nối getUpdates
MAX_MESSAGE_LENGTH = 2000  # giới hạn sendMessage của Zalo

# Định dạng tin nhắn (tham số parse_mode của sendMessage). Bỏ trống = văn bản thường.
PARSE_MODE_MARKDOWN = "markdown"
PARSE_MODE_HTML = "html"
PARSE_MODES = [PARSE_MODE_MARKDOWN, PARSE_MODE_HTML]

# Zalo gửi secret_token (đã đăng ký qua setWebhook) trong header này
WEBHOOK_SECRET_HEADER = "X-Bot-Api-Secret-Token"

# Event bắn lên Home Assistant event bus khi có tin nhắn đến
EVENT_MESSAGE_RECEIVED = f"{DOMAIN}_message_received"

# Loại event của entity "Update event" (suy ra từ event_name của Zalo,
# ví dụ message.text.received -> message_text_received)
EVENT_TYPES = [
    "message_text_received",
    "message_image_received",
    "message_sticker_received",
    "message_voice_received",
    "message_unsupported_received",
]

ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_CHAT_ID = "chat_id"
ATTR_MESSAGE = "message"
ATTR_PARSE_MODE = "parse_mode"
ATTR_PHOTO = "photo"
ATTR_CAPTION = "caption"
ATTR_ACTION = "action"
ATTR_VOICE_URL = "voice_url"
ATTR_FILE_URL = "file_url"
ATTR_FILE_NAME = "file_name"
ATTR_CAMERA_ENTITY_ID = "camera_entity_id"
ATTR_FILE_PATH = "file_path"
MAX_CAPTION_LENGTH = 2000  # giới hạn caption của sendPhoto
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # giới hạn an toàn phía HA khi tải ảnh lên
MAX_VOICE_BYTES = 16 * 1024 * 1024  # giới hạn tin nhắn thoại của Zalo (16MB, chỉ AAC)

SERVICE_SEND_MESSAGE = "send_message"
SERVICE_SEND_PHOTO = "send_photo"
SERVICE_SEND_VOICE = "send_voice"
SERVICE_SEND_FILE = "send_file"
SERVICE_SEND_CHAT_ACTION = "send_chat_action"

# Hành động hiển thị của bot (sendChatAction). upload_photo mới "sắp ra mắt" nên chưa đưa vào.
CHAT_ACTION_TYPING = "typing"
CHAT_ACTIONS = [CHAT_ACTION_TYPING]

# sendFile: tải lên tối đa 50MB (multipart), qua file_url tối đa 20MB (Zalo tự tải)
MAX_FILE_UPLOAD_BYTES = 50 * 1024 * 1024
MAX_FILE_NAME_LENGTH = 255
FILE_EXTENSIONS = (
    # tài liệu
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".odt", ".ods", ".odp", ".rtf", ".txt", ".csv",
    # tệp nén
    ".zip", ".rar", ".7z", ".gz",
    # hình ảnh
    ".png", ".jpg", ".jpeg", ".gif", ".webp",
    # âm thanh / video
    ".mp3", ".m4a", ".aac", ".wav", ".mp4", ".mov",
)  # fmt: skip
