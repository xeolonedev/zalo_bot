# Zalo Bot cho Home Assistant

🇻🇳 Tiếng Việt · 🇬🇧 [English](README.en.md)

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
![Phiên bản](https://img.shields.io/badge/version-0.6.0-blue.svg)
![Trạng thái](https://img.shields.io/badge/status-beta-yellow.svg)

Custom integration kết nối **Home Assistant** với **[Zalo Bot Platform](https://bot.zaloplatforms.com)**: gửi thông báo,
nhận tin nhắn để làm trigger cho automation, với cách dùng được thiết kế **giống integration Telegram bot** của Home Assistant.

> **English summary:** an unofficial Home Assistant custom integration for the Zalo Bot Platform
> (bot.zaloplatforms.com, *not* Zalo OA). It sends messages and photos, receives messages through long polling or
> webhooks, supports allowed chat IDs as sub-entries, a target picker, an update event entity, Markdown/HTML formatting,
> camera snapshots, voice messages, files, a typing indicator, optional Assist replies and diagnostics. The UI is available in Vietnamese and English; this README is in Vietnamese.

> **Lưu ý:** dự án cộng đồng, **không phải sản phẩm chính thức** và không liên quan tới Zalo hay VNG. Tên "Zalo" là
> nhãn hiệu của chủ sở hữu. Đây là bản beta, mới được thử trên một số cấu hình (xem [Hạn chế](#hạn-chế-đã-biết)).

## Có gì mới

**0.6.0**
- **Gửi tin nhắn thoại**: service `zalo_bot.send_voice`. Nhận mp3, wav, ogg, m4a, flac, aac... và tự đổi sang AAC bằng ffmpeg. Gửi được cho chat riêng và nhóm.
- **Gửi tệp**: service `zalo_bot.send_file` gửi PDF, Word, Excel, zip, ảnh, âm thanh, video... từ file trong máy (tối đa 50 MB) hoặc link HTTPS (tối đa 20 MB).

**0.5.0**
- **Gửi ảnh từ camera hoặc file**: `zalo_bot.send_photo` nhận thêm `camera_entity_id` và `file_path`. Ảnh được tải thẳng lên Zalo, không cần URL công khai.
- **Hiện "đang nhập..."**: service `zalo_bot.send_chat_action`.
- **Trò chuyện với Assist / AI** (tuỳ chọn, mặc định tắt, thử nghiệm): nhắn cho bot, Assist xử lý rồi trả lời lại trên Zalo. Bật ở từng chat bằng *Cấu hình lại*.

## Mục lục

- [Có gì mới](#có-gì-mới)
- [Tính năng](#tính-năng)
- [Yêu cầu](#yêu-cầu)
- [Cài đặt](#cài-đặt)
- [Bắt đầu nhanh](#bắt-đầu-nhanh)
- [Ba nền tảng: Broadcast, Polling, Webhooks](#ba-nền-tảng-broadcast-polling-webhooks)
- [Chat ID được phép](#chat-id-được-phép)
- [Thiết bị và entity](#thiết-bị-và-entity)
- [Nhận tin nhắn](#nhận-tin-nhắn)
- [Gửi tin nhắn](#gửi-tin-nhắn)
- [Trò chuyện với Assist / AI](#trò-chuyện-với-assist--ai)
- [Ví dụ automation](#ví-dụ-automation)
- [Bảo mật](#bảo-mật)
- [Chẩn đoán và xử lý sự cố](#chẩn-đoán-và-xử-lý-sự-cố)
- [Hạn chế đã biết](#hạn-chế-đã-biết)
- [Nâng cấp từ bản cũ](#nâng-cấp-từ-bản-cũ)
- [Chuyển từ Telegram bot](#chuyển-từ-telegram-bot)
- [Lịch sử phiên bản](#lịch-sử-phiên-bản)
- [Đóng góp và giấy phép](#đóng-góp-và-giấy-phép)

## Tính năng

- **Ba nền tảng**, chọn ngay khi thêm bot và đổi được sau bằng *Cấu hình lại*:
  **Broadcast** (chỉ gửi), **Polling** (nhận tin, không cần URL công khai), **Webhooks** (nhận tin tức thì).
- **Chat ID được phép**: mỗi chat là một mục con có thiết bị và entity `notify` riêng. Chỉ các chat này mới gửi được tin
  vào Home Assistant.
- **Ô chọn mục tiêu** trong action: chọn chat từ danh sách đã cấu hình, không cần gõ Chat ID.
- Entity **Update event** hiện tin nhắn vừa nhận (văn bản, ảnh, sticker, thoại, loại khác).
- Sự kiện **`zalo_bot_message_received`** trên event bus (kèm dữ liệu gốc `raw`) để làm trigger.
- Service **`zalo_bot.send_message`** (có chọn định dạng **Markdown / HTML**), **`zalo_bot.send_photo`** (URL, camera hoặc file),
  **`zalo_bot.send_voice`** (tin nhắn thoại, tự đổi sang AAC), **`zalo_bot.send_file`** (PDF, Office, zip...) và
  **`zalo_bot.send_chat_action`** ("đang nhập...").
- **Trả lời bằng Assist / AI** cho từng chat (tuỳ chọn).
- Webhooks tự sinh khoá bí mật, kiểm tra header `X-Bot-Api-Secret-Token`, và **tự rơi về Polling** nếu không bật được.
- Tin dài hơn 2000 ký tự được **tự tách** thành nhiều tin.
- **Tải xuống chẩn đoán** (token, khoá bí mật, chat ID được ẩn).
- Giao diện **tiếng Việt và tiếng Anh**.

## Yêu cầu

- Home Assistant bản mới. Integration dùng *config subentries* và API device registry của năm 2026,
  được thử trên **Home Assistant 2026.11**. Bản cũ hơn có thể không chạy được.
- Một bot tạo trên **[bot.zaloplatforms.com](https://bot.zaloplatforms.com)** (Zalo Bot Platform, không phải Zalo OA
  hay bot dành cho doanh nghiệp) và **Bot Token** của bot đó.
- Chỉ cho nền tảng **Webhooks**: Home Assistant truy cập được từ internet qua **HTTPS** (Nabu Casa, External URL,
  Tailscale Funnel, Cloudflare Tunnel...).
- Không cần cài thêm thư viện Python nào.
- **ffmpeg**: chỉ cần khi gửi tin thoại không phải file `.aac`. Có sẵn trên Home Assistant OS, Supervised và Docker chính thức.

## Cài đặt

### Qua HACS (custom repository)

Cách nhanh, bấm nút này rồi chọn Home Assistant của bạn (qua [My Home Assistant](https://my.home-assistant.io)):

[![Mở Home Assistant và thêm repository này vào HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=xeolonedev&repository=zalo_bot&category=integration)

Hoặc làm thủ công:

1. Trong HACS, mở menu ⋮ → **Custom repositories**.
2. Thêm địa chỉ `https://github.com/xeolonedev/zalo_bot`, chọn loại **Integration**.
3. Tìm **Zalo Bot** trong HACS, bấm **Download**.
4. **Khởi động lại Home Assistant.**

### Thủ công

1. Tải bản phát hành mới nhất và giải nén.
2. Copy thư mục `custom_components/zalo_bot` vào `<thư mục config của HA>/custom_components/`.
   Thư mục config thường là `/config` (trong add-on SSH hoặc File editor).
3. **Khởi động lại Home Assistant.**

## Bắt đầu nhanh

1. Vào [bot.zaloplatforms.com](https://bot.zaloplatforms.com), đăng nhập bằng tài khoản Zalo, tạo bot và sao chép
   **Bot Token**.
2. Trong Home Assistant: **Settings → Devices & services → Add integration → Zalo Bot**.
3. Chọn nền tảng (khuyến nghị **Polling** để thử trước), dán **Bot Token**, hoàn tất.
4. Mở Zalo, **nhắn một tin cho bot**. Vì chat của bạn chưa được phép nên Home Assistant hiện một thông báo
   (biểu tượng chuông) kèm **Chat ID**.
5. Vào integration Zalo Bot → **Thêm chat ID được phép**, dán Chat ID đó (đặt tên tuỳ ý).
6. Xong. Từ lúc này tin của chat đó đi vào Home Assistant, và entity `notify` của chat dùng để gửi tin ngược lại.

Thử gửi: **Developer tools → Actions → Zalo Bot: Gửi tin nhắn**, chọn chat ở ô mục tiêu, nhập nội dung.

## Ba nền tảng: Broadcast, Polling, Webhooks

| Nền tảng | Gửi tin | Nhận tin | Cần URL công khai | Ghi chú |
|---|---|---|---|---|
| **Broadcast** | Có | Không | Không | Không tạo entity Update event. |
| **Polling** | Có | Có (`getUpdates`, giữ kết nối 30 giây) | Không | Đơn giản nhất, nên dùng để bắt đầu. |
| **Webhooks** | Có | Có, tức thì | **Có (HTTPS)** | Zalo gọi vào Home Assistant. |

Zalo không cho dùng đồng thời `getUpdates` và webhook. Integration tự xử lý: Polling và Broadcast gọi `deleteWebhook`
khi khởi động, Webhooks gọi `setWebhook`. Đổi nền tảng bằng menu ⋮ của integration → **Cấu hình lại**.

### Cấu hình Webhooks

Khi chọn **Webhooks**, một hộp thoại riêng hiện ra:

- **URL gốc của webhook**: điền sẵn từ *External URL* hoặc Nabu Casa của Home Assistant nếu có. Nếu bạn dùng cách khác,
  nhập địa chỉ HTTPS công khai, ví dụ `https://ten-may.ts.net`, **không** kèm `/api/webhook/...`.
- **Khoá bí mật webhook**: được sinh ngẫu nhiên sẵn (48 ký tự). Bạn có thể giữ nguyên hoặc đổi, dài 8-256 ký tự gồm chữ,
  số, `_` và `-`.

Integration tự tạo `webhook_id`, đăng ký handler tại `https://<URL gốc>/api/webhook/<webhook_id>`, gọi `setWebhook` rồi
xem kết quả `verification` của Zalo. Mọi request tới webhook đều phải mang đúng khoá bí mật trong header
`X-Bot-Api-Secret-Token`, sai thì trả 403.

Nếu không bật được webhook (không có URL HTTPS, Zalo không gọi được URL...), integration ghi lỗi vào log và **tự chạy
Polling** để không mất tin. Khi xoá bot, webhook phía Zalo cũng được gỡ.

Gợi ý cho Webhooks:

- Địa chỉ `*.ts.net` chỉ dùng được cho Zalo khi bạn đã bật **Tailscale Funnel**, vì Zalo không nằm trong mạng Tailscale
  của bạn.
- Nếu Home Assistant đứng sau reverse proxy hoặc tunnel, cần cấu hình trong `configuration.yaml`:
  ```yaml
  http:
    use_x_forwarded_for: true
    trusted_proxies:
      - 127.0.0.1
      # thêm địa chỉ của proxy/tunnel của bạn
  ```

## Chat ID được phép

Mỗi chat bạn muốn nhắn qua bot được thêm bằng nút **Thêm chat ID được phép** trên trang integration. Mỗi chat:

- là một **mục con** có **thiết bị** riêng (model `Allowed chat ID`), gắn dưới thiết bị của bot,
- có một entity **`notify`** để gửi tin tới chat đó,
- được phép gửi tin **vào** Home Assistant.

Tin từ chat **chưa được phép** bị bỏ qua và Home Assistant hiện thông báo kèm Chat ID để bạn thêm nhanh nếu muốn.
Xoá một mục con là thu hồi quyền của chat đó.

## Thiết bị và entity

| Thiết bị | Entity | Ghi chú |
|---|---|---|
| **Bot** (tên bot) | `event` **Update event** | Không có khi nền tảng là Broadcast. |
| **Mỗi chat được phép** | `notify` (tên theo chat) | Dùng với `notify.send_message`. |

Entity **Update event** có các loại sự kiện: `message_text_received`, `message_image_received`,
`message_sticker_received`, `message_voice_received`, `message_unsupported_received`. Thuộc tính đi kèm:
`chat_id`, `chat_type`, `user_id`, `user_name`, `text`, `message_id`.

## Nhận tin nhắn

Mỗi tin từ chat được phép sinh ra hai thứ: cập nhật entity **Update event**, và sự kiện **`zalo_bot_message_received`**
trên event bus. Dữ liệu của sự kiện:

| Trường | Ý nghĩa |
|---|---|
| `entry_id` | ID của bot (config entry) nhận tin |
| `event_name` | Loại sự kiện gốc của Zalo, ví dụ `message.text.received` |
| `chat_id` | Chat gửi tin |
| `chat_type` | Loại chat, ví dụ `PRIVATE` |
| `user_id`, `user_name` | Người gửi |
| `text` | Nội dung văn bản (trống với ảnh, sticker, thoại) |
| `message_id` | ID tin nhắn |
| `raw` | Dữ liệu gốc đầy đủ từ Zalo |

Cách nhanh để xem tận mắt: **Developer tools → Events → Listen to events**, nhập `zalo_bot_message_received`,
bấm *Start listening* rồi nhắn cho bot.

## Gửi tin nhắn

### `zalo_bot.send_message`

| Trường | Bắt buộc | Mô tả |
|---|---|---|
| `message` | Có | Nội dung. Trên 2000 ký tự sẽ tự tách ở cuối dòng. |
| `parse_mode` | Không | `markdown` hoặc `html`. Bỏ trống = văn bản thường. |
| mục tiêu (`entity_id` / `device_id`) | Không | Chọn chat từ danh sách đã cấu hình, chọn được nhiều chat. |
| `chat_id` | Không | Danh sách Chat ID nhập tay, cộng thêm vào các chat đã chọn. Dùng cho template. |
| `config_entry_id` | Không | Chọn bot khi có nhiều bot. Bỏ trống = bot đầu tiên. |

Không chọn chat nào và không nhập `chat_id` thì tin gửi tới **chat được phép đầu tiên** của bot.

**Định dạng tin nhắn** (theo tài liệu Zalo): Markdown hỗ trợ `**đậm**`, `_nghiêng_`, `~~gạch ngang~~`; HTML hỗ trợ
`<b>`, `<i>`, `<s>`. Nội dung động có ký tự `_` hoặc `*` có thể bị hiểu thành định dạng, nên để trống `parse_mode` nếu nội
dung không do bạn kiểm soát.

### `zalo_bot.send_photo`

Chọn **một** trong ba nguồn ảnh. Với camera và file, ảnh được **tải thẳng lên Zalo**, không cần URL công khai.

| Trường | Bắt buộc | Mô tả |
|---|---|---|
| `photo` | Một trong ba | URL ảnh **truy cập được từ internet**. |
| `camera_entity_id` | Một trong ba | Entity camera, bot chụp một ảnh rồi gửi. |
| `file_path` | Một trong ba | Đường dẫn file ảnh, phải nằm trong thư mục cho phép của `allowlist_external_dirs`. |
| `caption` | Không | Chú thích ảnh, tối đa 2000 ký tự (dài hơn bị cắt). |
| mục tiêu, `chat_id`, `config_entry_id` | Không | Giống `send_message`. |

Ảnh từ camera và file tối đa 10 MB (giới hạn phía Home Assistant).

### `zalo_bot.send_voice`

Gửi tin nhắn thoại, vào chat riêng hoặc nhóm. Chọn **một** trong hai nguồn.

| Trường | Bắt buộc | Mô tả |
|---|---|---|
| `file_path` | Một trong hai | File âm thanh trong thư mục cho phép của `allowlist_external_dirs`. |
| `voice_url` | Một trong hai | Link **HTTPS công khai** trỏ thẳng tới file âm thanh. |
| mục tiêu, `chat_id`, `config_entry_id` | Không | Giống `send_message`. |

Zalo chỉ nhận **AAC** (`.aac`), tối đa **16 MB**, không kèm chú thích. File `.aac` được gửi nguyên. Các định dạng khác
(mp3, wav, ogg, m4a, flac...) được **tự đổi sang AAC bằng ffmpeg** của Home Assistant rồi tải lên. Link không phải `.aac`
được tải về để đổi.

### `zalo_bot.send_file`

Gửi tệp tới chat riêng hoặc nhóm. Chọn **một** trong hai nguồn.

| Trường | Bắt buộc | Mô tả |
|---|---|---|
| `file_path` | Một trong hai | File trong thư mục cho phép của `allowlist_external_dirs`, tải lên tối đa **50 MB**. |
| `file_url` | Một trong hai | Link **HTTPS công khai** trỏ thẳng tới tệp, Zalo tự tải, tối đa **20 MB**. |
| `file_name` | Không | Tên hiển thị trong chat, tối đa 255 ký tự. Phần mở rộng phải đúng với tệp. Bỏ trống thì dùng tên gốc. |
| `caption` | Không | Chú thích, tối đa 2000 ký tự. |
| mục tiêu, `chat_id`, `config_entry_id` | Không | Giống `send_message`. |

Các đuôi Zalo hỗ trợ: `pdf`, `doc`, `docx`, `xls`, `xlsx`, `ppt`, `pptx`, `odt`, `ods`, `odp`, `rtf`, `txt`, `csv`, `zip`,
`rar`, `7z`, `gz`, `png`, `jpg`, `jpeg`, `gif`, `webp`, `mp3`, `m4a`, `aac`, `wav`, `mp4`, `mov`. Sai đuôi thì báo lỗi ngay.
Lỗi từ Zalo (431 link không hợp lệ, 432 định dạng không hỗ trợ, 433 quá dung lượng) hiện nguyên mô tả trong thông báo lỗi.

### `zalo_bot.send_chat_action`

Làm bot hiện trạng thái tạm thời trong chat. Hiện Zalo chỉ hỗ trợ `typing` ("đang nhập..."), còn `upload_photo` ghi là
"sắp ra mắt".

| Trường | Bắt buộc | Mô tả |
|---|---|---|
| `action` | Không | `typing` (mặc định). |
| mục tiêu, `chat_id`, `config_entry_id` | Không | Giống `send_message`. |

> **Hạn mức tin nhắn:** theo tài liệu Zalo, mỗi lần gọi `sendVoice` và `sendFile` được tính vào **hạn mức tin nhắn hàng
> tháng** của bot. Xem mục *Giá gói* trên [bot.zaloplatforms.com](https://bot.zaloplatforms.com) để biết hạn mức của bạn.

### `notify.send_message`

Mỗi chat được phép có entity `notify` riêng, nhận `message` và `title` (tiêu đề được ghép lên đầu tin). Gửi văn bản thường.

## Trò chuyện với Assist / AI

Mỗi chat được phép có tuỳ chọn **Trả lời bằng Assist / AI** (tính năng thử nghiệm, mặc định tắt). Khi bật, tin văn bản từ chat
đó được gửi cho Assist hoặc conversation agent bạn chọn (ví dụ một agent AI), rồi câu trả lời được gửi lại về Zalo.
Ví dụ nhắn "bật đèn phòng khách" thì bot trả lời kết quả.

- Bật khi thêm chat (**Thêm chat ID được phép**) hoặc với chat đã có: menu ⋮ của chat → **Cấu hình lại**.
- Ô **Conversation agent** để trống thì dùng agent mặc định của Home Assistant.
- Mạch hội thoại được giữ riêng cho từng chat. Trong lúc Assist xử lý, bot hiện "đang nhập...".
- Cần nền tảng **Polling** hoặc **Webhooks** để nhận tin. Broadcast chỉ gửi nên không dùng được.
- Tin vẫn bắn sự kiện `zalo_bot_message_received`, nên có thể dùng song song với automation. Mỗi câu trả lời là một tin gửi
  đi, tính vào hạn mức tin nhắn của bot.

## Ví dụ automation

Thay `notify.ten_chat_cua_ban` bằng entity notify thật của chat bạn (xem ở trang thiết bị của chat).

**Gửi cảnh báo tới một chat đã cấu hình**
```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.cua_chinh
    to: "on"
actions:
  - action: zalo_bot.send_message
    target:
      entity_id: notify.ten_chat_cua_ban
    data:
      parse_mode: markdown
      message: "**Cảnh báo:** cửa chính đang mở lúc {{ now().strftime('%H:%M') }}"
```

**Gửi tới nhiều chat cùng lúc**
```yaml
actions:
  - action: zalo_bot.send_message
    target:
      entity_id:
        - notify.chat_cua_toi
        - notify.chat_cua_vo
    data:
      message: "Có người bấm chuông cửa"
```

**Điều khiển nhà bằng tin nhắn và trả lời đúng người nhắn**
```yaml
triggers:
  - trigger: event
    event_type: zalo_bot_message_received
conditions:
  - "{{ trigger.event.data.text | lower | trim == 'bat den' }}"
actions:
  - action: light.turn_on
    target:
      entity_id: light.phong_khach
  - action: zalo_bot.send_message
    data:
      chat_id: "{{ trigger.event.data.chat_id }}"
      message: "Đã bật đèn phòng khách ✅"
```

**Chụp ảnh camera và gửi khi có chuyển động**
```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.cua_truoc_chuyen_dong
    to: "on"
actions:
  - action: zalo_bot.send_chat_action
    target:
      entity_id: notify.ten_chat_cua_ban
  - action: zalo_bot.send_photo
    target:
      entity_id: notify.ten_chat_cua_ban
    data:
      camera_entity_id: camera.cua_truoc
      caption: "Có chuyển động ở cửa trước"
```

**Gửi tin nhắn thoại cảnh báo** (mp3, wav... tự đổi sang AAC)
```yaml
actions:
  - action: zalo_bot.send_voice
    target:
      entity_id: notify.ten_chat_cua_ban
    data:
      file_path: /config/www/canh_bao.mp3
```

**Gửi tệp báo cáo**
```yaml
actions:
  - action: zalo_bot.send_file
    target:
      entity_id: notify.ten_chat_cua_ban
    data:
      file_path: /config/www/bao-cao.pdf
      file_name: "Báo cáo tháng 8.pdf"
      caption: "Báo cáo tháng 8"
```

**Dùng entity Update event làm trigger** (đổi tên entity cho đúng với bot của bạn)
```yaml
triggers:
  - trigger: state
    entity_id: event.ten_bot_update_event
conditions:
  - "{{ state_attr('event.ten_bot_update_event', 'event_type') == 'message_text_received' }}"
  - "{{ state_attr('event.ten_bot_update_event', 'text') == 'bat den' }}"
actions:
  - action: light.turn_on
    target:
      entity_id: light.phong_khach
```

## Bảo mật

- **Chỉ chat trong danh sách mới tới được automation.** Tin từ chat khác bị chặn trước khi sinh ra sự kiện.
  Chỉ thêm các chat bạn tin tưởng.
- Với hành động nhạy cảm (khoá cửa, tắt báo động...), nên đặt thêm điều kiện kiểm tra `user_id` hoặc `chat_id` cụ thể
  trong automation.
- **Bot Token** và **khoá bí mật webhook** nằm trong config entry của Home Assistant, không nằm trong mã nguồn.
  Đừng đăng chúng lên mạng. Tải xuống chẩn đoán đã tự ẩn các giá trị này, nhưng vẫn nên xem lại trước khi chia sẻ log.
- Webhook so khớp khoá bí mật bằng phép so sánh thời gian hằng số và trả 403 khi sai.
- Nếu nghi ngờ lộ token, tạo lại token trên bot.zaloplatforms.com rồi nhập lại khi Home Assistant yêu cầu
  (*reauthentication*).

## Chẩn đoán và xử lý sự cố

**Bật log chi tiết** trong `configuration.yaml`, rồi khởi động lại:
```yaml
logger:
  logs:
    custom_components.zalo_bot: debug
```
Xem log ở **Settings → System → Logs**, lọc theo `zalo_bot`. Có thể **Tải xuống chẩn đoán** ở trang integration.

| Triệu chứng | Nguyên nhân và cách xử lý |
|---|---|
| Nhắn bot mà không có sự kiện | Chat chưa được phép (xem thông báo có biểu tượng chuông, thêm Chat ID). Nền tảng là Broadcast thì không nhận tin. |
| Log: `Bỏ qua tin nhắn từ chat chưa được cho phép` | Thêm chat đó bằng *Thêm chat ID được phép*. |
| Webhooks không bật, log báo `setWebhook thất bại` hoặc `Zalo không gọi được webhook` | URL không phải HTTPS công khai, hoặc proxy chặn. Kiểm tra URL, thử mở từ ngoài mạng, xem `use_x_forwarded_for`. Integration đang chạy Polling thay thế. |
| Log: `Webhook Zalo bị từ chối: sai secret token` | Có request tới webhook không mang đúng khoá (có thể là quét ngẫu nhiên từ internet). Nếu bạn vừa đổi khoá, hãy *Cấu hình lại* để đăng ký lại với Zalo. |
| Lỗi `Không tìm thấy bot với config_entry_id ...` trong automation | Automation giữ ID của bot cũ sau khi bạn xoá và thêm lại integration. Mở action, chọn lại ô **Bot** hoặc để trống. |
| Gửi thoại báo `ffmpeg was not found` | Cài ffmpeg hoặc dùng file `.aac` có sẵn. Home Assistant OS, Supervised và Docker chính thức đã có ffmpeg. |
| Gửi thoại hoặc tệp báo mã 428, 431, 432, 433 | File không hợp lệ: sai định dạng, link không phải HTTPS công khai trỏ thẳng tới tệp, hoặc quá dung lượng. Mô tả chi tiết nằm trong thông báo lỗi. |
| Gửi ảnh từ file báo `is not allowed` | Thêm thư mục chứa file vào `allowlist_external_dirs` trong `configuration.yaml`. |
| Ô Chat ID hiện `Translation error` | Cập nhật lên bản 0.3.4 trở lên rồi tải lại trang (Ctrl+F5). |
| Không thấy ô mục tiêu hoặc ô định dạng sau khi cập nhật | Khởi động lại Home Assistant và tải lại trang để trình duyệt nạp lại danh sách service. |
| `Setup failed for custom integration 'zalo_bot'` | Gửi kèm log đầy đủ khi tạo issue. Lỗi thường gặp khi Home Assistant đổi API nội bộ. |

## Hạn chế đã biết

- **Bản beta**, chưa có kiểm thử tự động, mới chạy thật trên một số cấu hình.
- Ảnh từ camera hoặc file tối đa 10 MB (giới hạn phía Home Assistant). Tin thoại chỉ nhận AAC tối đa 16 MB, tệp tối đa 50 MB.
- Tính năng Assist / AI còn **thử nghiệm**, chưa được kiểm thử rộng.
- Ảnh, sticker, tin thoại gửi tới chỉ sinh **sự kiện** (loại `message_image_received`...), chưa tải file về.
- `parse_mode` chỉ có ở `send_message`. `send_photo`, `send_file` và entity `notify` gửi văn bản thường.
- Chưa hỗ trợ nút bấm và sticker gửi đi. Hạn mức tin nhắn hàng tháng do Zalo quy định, integration không đếm hộ.
- Khi có nhiều bot, service dùng bot đầu tiên nếu không chỉ định `config_entry_id`.
- Integration chỉ dựa vào các API được [tài liệu của Zalo](https://bot.zaloplatforms.com/docs) mô tả. Zalo thay đổi API
  thì có thể phải cập nhật.

## Nâng cấp từ bản cũ

Bản 0.3 trở lên có cấu hình dạng mới, nên bản 0.1 và 0.2 được **tự chuyển đổi** khi khởi động:
- `mode` thành nền tảng (Polling hoặc Webhooks),
- chat mặc định và danh sách chat được phép thành các mục con *Chat ID được phép*.

**Khác biệt cần biết:** bản mới **chỉ nhận tin từ chat có trong danh sách**. Trước đây để trống danh sách là nhận từ tất cả.
Nếu trước đó bạn để trống, hãy tự thêm chat sau khi nâng cấp.

## Chuyển từ Telegram bot

| Telegram bot của Home Assistant | Zalo Bot |
|---|---|
| Platform: Broadcast / Polling / Webhooks | Giống hệt |
| Add allowed chat ID | **Thêm chat ID được phép** |
| Thiết bị và entity notify cho từng chat | Giống |
| Entity Update event | Giống |
| `telegram_bot.send_message` | `zalo_bot.send_message` |
| `telegram_bot.send_photo` | `zalo_bot.send_photo` (URL, camera hoặc file) |
| `telegram_bot.send_voice`, `send_document` | `zalo_bot.send_voice`, `zalo_bot.send_file` |
| `telegram_bot.send_chat_action` | `zalo_bot.send_chat_action` (chỉ `typing`) |
| Sự kiện `telegram_text`, `telegram_command`... | `zalo_bot_message_received` (một sự kiện, phân biệt bằng `event_name` và `text`) |
| Nút bấm, lệnh gọi lại, chỉnh sửa tin | Chưa có |

## Lịch sử phiên bản

- **0.6.0**: gửi tin nhắn thoại (`send_voice`, tự đổi sang AAC bằng ffmpeg) và gửi tệp (`send_file`); sửa cảnh báo `DeviceInfo['via_device_id']`.
- **0.5.0**: gửi ảnh từ camera hoặc file bằng `send_photo` (tải thẳng lên Zalo), `send_chat_action` ("đang nhập..."), tuỳ chọn trả lời bằng Assist / AI cho từng chat.
- **0.4.0**: chọn định dạng tin nhắn Markdown / HTML cho `send_message`.
- **0.3.x**: viết lại theo kiểu Telegram bot (chọn nền tảng, chat ID được phép dạng mục con, Update event, chẩn đoán,
  ô chọn mục tiêu); hộp thoại riêng cho URL và khoá bí mật webhook; chuyển sang `via_device_id`; sửa lỗi import và lỗi dịch.
- **0.2.0**: thêm chế độ webhook.
- **0.1.x**: bản đầu (polling, `notify`, hai service gửi tin).

## Đóng góp và giấy phép

Rất hoan nghênh issue và pull request. Khi báo lỗi, vui lòng kèm: phiên bản Home Assistant, phiên bản integration,
nền tảng đang dùng, và đoạn log lọc theo `zalo_bot` (đã che token, khoá bí mật, Chat ID).

Giấy phép: [Apache License 2.0](LICENSE).
