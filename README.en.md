# Zalo Bot for Home Assistant

🇻🇳 [Tiếng Việt](README.md) · 🇬🇧 English

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
![Version](https://img.shields.io/badge/version-0.6.0-blue.svg)
![Status](https://img.shields.io/badge/status-beta-yellow.svg)

A **Home Assistant** custom integration for the **[Zalo Bot Platform](https://bot.zaloplatforms.com)**. Send notifications,
receive messages as automation triggers, and manage everything from the UI with a workflow **modeled on Home Assistant's
Telegram bot integration**.

> **Unofficial.** This is a community project. It is not affiliated with, endorsed by, or supported by Zalo or VNG.
> "Zalo" is a trademark of its owner. It targets the **Zalo Bot Platform** (bot.zaloplatforms.com), *not* Zalo OA
> (Official Account) or enterprise bots. This is a **beta**: it has been tested on a limited number of setups
> (see [Known limitations](#known-limitations)).

## What's new

**0.6.0**
- **Voice messages**: the `zalo_bot.send_voice` service. It takes mp3, wav, ogg, m4a, flac, aac... and converts to AAC with ffmpeg. Works in private chats and groups.
- **Files**: the `zalo_bot.send_file` service sends PDF, Word, Excel, zip, images, audio, video... from a local file (up to 50 MB) or an HTTPS link (up to 20 MB).

**0.5.0**
- **Photos from a camera or file**: `zalo_bot.send_photo` also takes `camera_entity_id` and `file_path`. The image is uploaded straight to Zalo, so no public URL is needed.
- **Typing indicator**: the `zalo_bot.send_chat_action` service.
- **Chat with Assist / AI** (optional, off by default, experimental): message the bot, Assist handles it and replies on Zalo. Turn it on per chat with *Reconfigure*.

## Table of contents

- [What's new](#whats-new)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Platforms: Broadcast, Polling, Webhooks](#platforms-broadcast-polling-webhooks)
- [Allowed chat IDs](#allowed-chat-ids)
- [Devices and entities](#devices-and-entities)
- [Receiving messages](#receiving-messages)
- [Sending messages](#sending-messages)
- [Chat with Assist / AI](#chat-with-assist--ai)
- [Automation examples](#automation-examples)
- [Security](#security)
- [Diagnostics and troubleshooting](#diagnostics-and-troubleshooting)
- [Known limitations](#known-limitations)
- [Upgrading from older versions](#upgrading-from-older-versions)
- [Coming from the Telegram bot integration](#coming-from-the-telegram-bot-integration)
- [Changelog](#changelog)
- [Contributing and license](#contributing-and-license)

## Features

- **Three platforms**, chosen when you add the bot and changeable later through *Reconfigure*:
  **Broadcast** (send only), **Polling** (receive, no public URL needed), **Webhooks** (instant delivery).
- **Allowed chat IDs**: each chat is a sub-entry with its own device and `notify` entity. Only these chats can send
  messages into Home Assistant.
- A **target picker** in actions: choose chats from your configured list instead of typing Chat IDs.
- An **Update event** entity showing the latest received message (text, image, sticker, voice, other).
- A **`zalo_bot_message_received`** event on the event bus (including the raw payload) for use as a trigger.
- **`zalo_bot.send_message`** (with selectable **Markdown / HTML** formatting), **`zalo_bot.send_photo`** (URL, camera or file),
  **`zalo_bot.send_voice`** (voice messages, converted to AAC automatically), **`zalo_bot.send_file`** (PDF, Office, zip...) and
  **`zalo_bot.send_chat_action`** (typing indicator) services.
- Optional **replies with Assist / AI** per chat.
- Webhooks generate a secret automatically, verify the `X-Bot-Api-Secret-Token` header, and **fall back to Polling**
  if they cannot be enabled.
- Messages longer than 2000 characters are **split automatically**.
- **Download diagnostics** (token, secret and chat IDs are redacted).
- UI in **Vietnamese and English**.

## Requirements

- A recent Home Assistant release. The integration uses *config subentries* and the 2026 device registry APIs, and has
  been tested on **Home Assistant 2026.11**. Older releases may not work.
- A bot created on **[bot.zaloplatforms.com](https://bot.zaloplatforms.com)** (Zalo Bot Platform, not Zalo OA or an
  enterprise bot) and its **Bot Token**.
- **Webhooks platform only:** Home Assistant reachable from the internet over **HTTPS** (Nabu Casa, External URL,
  Tailscale Funnel, Cloudflare Tunnel, ...).
- No additional Python packages are required.
- **ffmpeg**: only needed to send voice messages that are not already `.aac`. It is included in Home Assistant OS, Supervised and the official Docker image.

## Installation

### HACS (custom repository)

The quick way: click this button and pick your Home Assistant (through [My Home Assistant](https://my.home-assistant.io)):

[![Open your Home Assistant instance and add this repository to HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=xeolonedev&repository=zalo_bot&category=integration)

Or do it manually:

1. In HACS, open the ⋮ menu → **Custom repositories**.
2. Add `https://github.com/xeolonedev/zalo_bot` and choose the **Integration** category.
3. Find **Zalo Bot** in HACS and click **Download**.
4. **Restart Home Assistant.**

### Manual

1. Download the latest release and extract it.
2. Copy the `custom_components/zalo_bot` folder into `<your HA config folder>/custom_components/`.
   The config folder is usually `/config` (in the SSH or File editor add-on).
3. **Restart Home Assistant.**

## Quick start

1. Go to [bot.zaloplatforms.com](https://bot.zaloplatforms.com), sign in with your Zalo account, create a bot and copy
   its **Bot Token**.
2. In Home Assistant: **Settings → Devices & services → Add integration → Zalo Bot**.
3. Choose a platform (**Polling** is recommended to start), paste the **Bot Token** and finish.
4. Open Zalo and **send any message to your bot**. Because your chat is not allowed yet, Home Assistant shows a
   notification (the bell icon) containing your **Chat ID**.
5. Open the Zalo Bot integration → **Add allowed chat ID**, paste that Chat ID (and optionally a name).
6. Done. Messages from that chat now reach Home Assistant, and the chat's `notify` entity sends messages back.

To test sending: **Developer tools → Actions → Zalo Bot: Send message**, pick the chat in the target field and enter a
message.

## Platforms: Broadcast, Polling, Webhooks

| Platform | Send | Receive | Public URL needed | Notes |
|---|---|---|---|---|
| **Broadcast** | Yes | No | No | No Update event entity is created. |
| **Polling** | Yes | Yes (`getUpdates`, 30-second long poll) | No | Simplest option, best for getting started. |
| **Webhooks** | Yes | Yes, instantly | **Yes (HTTPS)** | Zalo calls Home Assistant. |

Zalo does not allow `getUpdates` and a webhook at the same time. The integration handles this for you: Polling and
Broadcast call `deleteWebhook` on startup, Webhooks calls `setWebhook`. Change the platform from the integration's ⋮
menu → **Reconfigure**.

### Configuring Webhooks

Choosing **Webhooks** opens a dedicated dialog:

- **Webhook base URL**: pre-filled from Home Assistant's *External URL* or Nabu Casa when available. Otherwise enter your
  public HTTPS address, for example `https://my-host.ts.net`, **without** `/api/webhook/...`.
- **Webhook secret**: generated randomly for you (48 characters). Keep it or change it; it must be 8-256 characters made
  of letters, digits, `_` and `-`.

The integration creates a `webhook_id`, registers a handler at `https://<base URL>/api/webhook/<webhook_id>`, calls
`setWebhook`, and inspects Zalo's `verification` result. Every request to the webhook must carry the correct secret in the
`X-Bot-Api-Secret-Token` header, otherwise it gets a 403.

If the webhook cannot be enabled (no public HTTPS URL, Zalo cannot reach the URL, ...), the integration logs the error and
**runs Polling instead** so you do not lose messages. Removing the bot also removes the webhook on Zalo's side.

Tips for Webhooks:

- A `*.ts.net` address is only usable by Zalo if **Tailscale Funnel** is enabled, because Zalo is not on your tailnet.
- If Home Assistant is behind a reverse proxy or tunnel, configure `configuration.yaml`:
  ```yaml
  http:
    use_x_forwarded_for: true
    trusted_proxies:
      - 127.0.0.1
      # add the address of your proxy/tunnel
  ```

## Allowed chat IDs

Add each chat that should talk to the bot with the **Add allowed chat ID** button on the integration page. Each chat:

- is a **sub-entry** with its own **device** (model `Allowed chat ID`), nested under the bot's device,
- has a **`notify`** entity for sending messages to that chat,
- is allowed to send messages **into** Home Assistant.

Messages from a chat that is **not allowed** are ignored, and Home Assistant shows a notification with its Chat ID so you can
add it quickly if you want to. Deleting a sub-entry revokes that chat's access.

## Devices and entities

| Device | Entity | Notes |
|---|---|---|
| **Bot** (bot name) | `event` **Update event** | Not created when the platform is Broadcast. |
| **Each allowed chat** | `notify` (named after the chat) | Use with `notify.send_message`. |

The **Update event** entity has these event types: `message_text_received`, `message_image_received`,
`message_sticker_received`, `message_voice_received`, `message_unsupported_received`. Its attributes are `chat_id`,
`chat_type`, `user_id`, `user_name`, `text` and `message_id`.

## Receiving messages

Every message from an allowed chat produces two things: an update of the **Update event** entity, and a
**`zalo_bot_message_received`** event on the event bus. The event data:

| Field | Meaning |
|---|---|
| `entry_id` | ID of the bot (config entry) that received the message |
| `event_name` | Zalo's original event type, for example `message.text.received` |
| `chat_id` | The chat that sent the message |
| `chat_type` | Chat type, for example `PRIVATE` |
| `user_id`, `user_name` | The sender |
| `text` | Text content (empty for images, stickers, voice) |
| `message_id` | Message ID |
| `raw` | The complete original payload from Zalo |

The quickest way to see it live: **Developer tools → Events → Listen to events**, enter `zalo_bot_message_received`,
click *Start listening* and message your bot.

## Sending messages

### `zalo_bot.send_message`

| Field | Required | Description |
|---|---|---|
| `message` | Yes | Message text. Over 2000 characters it is split automatically at line ends. |
| `parse_mode` | No | `markdown` or `html`. Empty means plain text. |
| target (`entity_id` / `device_id`) | No | Pick chats from your configured list; multiple chats allowed. |
| `chat_id` | No | A list of manually entered Chat IDs, added to the chats chosen above. Useful with templates. |
| `config_entry_id` | No | Which bot to use when you have several. Empty means the first bot. |

If you pick no chat and enter no `chat_id`, the message goes to the bot's **first allowed chat**.

**Message formatting** (per Zalo's documentation): Markdown supports `**bold**`, `_italic_` and `~~strikethrough~~`; HTML
supports `<b>`, `<i>` and `<s>`. Dynamic content containing `_` or `*` may be interpreted as formatting, so leave
`parse_mode` empty if you do not control the text.

### `zalo_bot.send_photo`

Choose **one** of three photo sources. For a camera or file, the image is **uploaded straight to Zalo**, so no public URL is needed.

| Field | Required | Description |
|---|---|---|
| `photo` | One of three | A photo URL that is **reachable from the internet**. |
| `camera_entity_id` | One of three | A camera entity; the bot takes a snapshot and sends it. |
| `file_path` | One of three | Path to an image file inside a folder allowed by `allowlist_external_dirs`. |
| `caption` | No | Photo caption, up to 2000 characters (longer is truncated). |
| target, `chat_id`, `config_entry_id` | No | Same as `send_message`. |

Images from a camera or file are limited to 10 MB (a Home Assistant side limit).

### `zalo_bot.send_voice`

Sends a voice message to a private chat or a group. Choose **one** of two sources.

| Field | Required | Description |
|---|---|---|
| `file_path` | One of two | An audio file inside a folder allowed by `allowlist_external_dirs`. |
| `voice_url` | One of two | A **public HTTPS** link straight to the audio file. |
| target, `chat_id`, `config_entry_id` | No | Same as `send_message`. |

Zalo only accepts **AAC** (`.aac`), up to **16 MB**, with no caption. `.aac` files are sent as they are. Other formats
(mp3, wav, ogg, m4a, flac...) are **converted to AAC automatically with Home Assistant's ffmpeg** and then uploaded. A link
that is not `.aac` is downloaded first so it can be converted.

### `zalo_bot.send_file`

Sends a file to a private chat or a group. Choose **one** of two sources.

| Field | Required | Description |
|---|---|---|
| `file_path` | One of two | A file inside a folder allowed by `allowlist_external_dirs`, uploaded up to **50 MB**. |
| `file_url` | One of two | A **public HTTPS** link straight to the file; Zalo downloads it, up to **20 MB**. |
| `file_name` | No | Name shown in the chat, up to 255 characters. The extension must match the file. Empty uses the file's own name. |
| `caption` | No | Caption, up to 2000 characters. |
| target, `chat_id`, `config_entry_id` | No | Same as `send_message`. |

Extensions Zalo supports: `pdf`, `doc`, `docx`, `xls`, `xlsx`, `ppt`, `pptx`, `odt`, `ods`, `odp`, `rtf`, `txt`, `csv`, `zip`,
`rar`, `7z`, `gz`, `png`, `jpg`, `jpeg`, `gif`, `webp`, `mp3`, `m4a`, `aac`, `wav`, `mp4`, `mov`. A wrong extension fails
immediately. Errors from Zalo (431 invalid link, 432 unsupported format, 433 too large) show their description in the error message.

### `zalo_bot.send_chat_action`

Makes the bot show a temporary status in the chat. For now Zalo only supports `typing`; `upload_photo` is listed as
"coming soon".

| Field | Required | Description |
|---|---|---|
| `action` | No | `typing` (default). |
| target, `chat_id`, `config_entry_id` | No | Same as `send_message`. |

> **Message quota:** according to Zalo's documentation, every `sendVoice` and `sendFile` call counts toward the bot's
> **monthly message quota**. See *Pricing* on [bot.zaloplatforms.com](https://bot.zaloplatforms.com) for your quota.

### `notify.send_message`

Each allowed chat has its own `notify` entity that accepts `message` and `title` (the title is prepended to the message).
It sends plain text.

## Chat with Assist / AI

Each allowed chat has an option **Reply with Assist / AI** (experimental, off by default). When on, text messages from that
chat are sent to Assist or the conversation agent you pick (for example an AI agent), and the answer is sent back to Zalo.
For example, message "turn on the living room light" and the bot replies with the result.

- Turn it on when adding a chat (**Add allowed chat ID**) or for an existing chat: its ⋮ menu → **Reconfigure**.
- Leave **Conversation agent** empty to use Home Assistant's default agent.
- The conversation context is kept separately per chat. While Assist works, the bot shows "typing".
- Needs the **Polling** or **Webhooks** platform to receive messages. Broadcast only sends.
- Messages still fire the `zalo_bot_message_received` event, so you can combine this with automations. Every reply is an
  outgoing message and counts toward the bot's message quota.

## Automation examples

Replace `notify.your_chat_name` with the real notify entity of your chat (see the chat's device page).

**Send an alert to a configured chat**
```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.front_door
    to: "on"
actions:
  - action: zalo_bot.send_message
    target:
      entity_id: notify.your_chat_name
    data:
      parse_mode: markdown
      message: "**Warning:** the front door was opened at {{ now().strftime('%H:%M') }}"
```

**Send to several chats at once**
```yaml
actions:
  - action: zalo_bot.send_message
    target:
      entity_id:
        - notify.chat_me
        - notify.chat_partner
    data:
      message: "Someone rang the doorbell"
```

**Control the house by message and reply to whoever wrote**
```yaml
triggers:
  - trigger: event
    event_type: zalo_bot_message_received
conditions:
  - "{{ trigger.event.data.text | lower | trim == 'light on' }}"
actions:
  - action: light.turn_on
    target:
      entity_id: light.living_room
  - action: zalo_bot.send_message
    data:
      chat_id: "{{ trigger.event.data.chat_id }}"
      message: "Living room light is on ✅"
```

**Take a camera snapshot and send it on motion**
```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.front_door_motion
    to: "on"
actions:
  - action: zalo_bot.send_chat_action
    target:
      entity_id: notify.your_chat_name
  - action: zalo_bot.send_photo
    target:
      entity_id: notify.your_chat_name
    data:
      camera_entity_id: camera.front_door
      caption: "Motion at the front door"
```

**Send a voice alert** (mp3, wav... converted to AAC automatically)
```yaml
actions:
  - action: zalo_bot.send_voice
    target:
      entity_id: notify.your_chat_name
    data:
      file_path: /config/www/alert.mp3
```

**Send a report file**
```yaml
actions:
  - action: zalo_bot.send_file
    target:
      entity_id: notify.your_chat_name
    data:
      file_path: /config/www/report.pdf
      file_name: "August report.pdf"
      caption: "August report"
```

**Use the Update event entity as a trigger** (change the entity name to match your bot)
```yaml
triggers:
  - trigger: state
    entity_id: event.your_bot_update_event
conditions:
  - "{{ state_attr('event.your_bot_update_event', 'event_type') == 'message_text_received' }}"
  - "{{ state_attr('event.your_bot_update_event', 'text') == 'light on' }}"
actions:
  - action: light.turn_on
    target:
      entity_id: light.living_room
```

## Security

- **Only allowed chats reach your automations.** Messages from any other chat are blocked before an event is created.
  Only add chats you trust.
- For sensitive actions (door locks, disarming an alarm, ...), also add a condition on a specific `user_id` or `chat_id`
  in the automation.
- The **Bot Token** and the **webhook secret** live in Home Assistant's config entry, not in the source code. Never post
  them publicly. Downloaded diagnostics redact these values, but review any log before sharing it.
- The webhook compares the secret with a constant-time comparison and returns 403 on mismatch.
- If you suspect the token leaked, regenerate it on bot.zaloplatforms.com and enter the new one when Home Assistant asks
  (*reauthentication*).

## Diagnostics and troubleshooting

**Enable debug logging** in `configuration.yaml`, then restart:
```yaml
logger:
  logs:
    custom_components.zalo_bot: debug
```
Check **Settings → System → Logs** and filter by `zalo_bot`. You can also use **Download diagnostics** on the
integration page.

> Log messages and the "chat not allowed" notification are currently written in **Vietnamese**. The table below quotes the
> original text so you can find it, followed by its meaning.

| Symptom | Cause and fix |
|---|---|
| Messaging the bot produces no event | The chat is not allowed yet (look for the bell notification and add the Chat ID), or the platform is Broadcast, which does not receive. |
| Log: `Bỏ qua tin nhắn từ chat chưa được cho phép` ("ignoring a message from a chat that is not allowed") | Add that chat with *Add allowed chat ID*. |
| Webhooks do not start; log says `setWebhook thất bại` ("setWebhook failed") or `Zalo không gọi được webhook` ("Zalo could not call the webhook") | The URL is not public HTTPS, or a proxy blocks it. Check the URL, try opening it from outside your network, review `use_x_forwarded_for`. The integration is running Polling in the meantime. |
| Log: `Webhook Zalo bị từ chối: sai secret token` ("webhook rejected: wrong secret token") | A request reached the webhook without the right secret (this can be a random scan from the internet). If you just changed the secret, use *Reconfigure* to register it with Zalo again. |
| Automation error `Không tìm thấy bot với config_entry_id ...` ("bot with config_entry_id ... not found") | The automation holds the ID of a bot you deleted and re-added. Open the action and re-select the **Bot** field, or leave it empty. |
| Sending voice says `ffmpeg was not found` | Install ffmpeg or use a ready-made `.aac` file. Home Assistant OS, Supervised and the official Docker image include ffmpeg. |
| Sending voice or a file returns code 428, 431, 432 or 433 | The file is invalid: wrong format, a link that is not a public HTTPS link straight to the file, or too large. The details are in the error message. |
| Sending a photo from a file says `is not allowed` | Add the folder that holds the file to `allowlist_external_dirs` in `configuration.yaml`. |
| The Chat ID field shows `Translation error` | Update to 0.3.4 or later and reload the page (Ctrl+F5). |
| The target or format field is missing after an update | Restart Home Assistant and reload the page so the browser re-fetches the service list. |
| `Setup failed for custom integration 'zalo_bot'` | Include the full log when opening an issue. This usually happens when Home Assistant changes an internal API. |

## Known limitations

- **Beta**: no automated tests yet, and only run on a limited number of setups.
- Photos from a camera or file are limited to 10 MB (a Home Assistant side limit). Voice accepts AAC only, up to 16 MB; files up to 50 MB.
- The Assist / AI feature is **experimental** and has not been widely tested.
- Images, stickers and voice messages you receive only produce an **event** (type `message_image_received`, ...); the
  file is not downloaded.
- `parse_mode` exists only on `send_message`. `send_photo`, `send_file` and the `notify` entity send plain text.
- No buttons or outgoing stickers. The monthly message quota is set by Zalo; the integration does not count it for you.
- With several bots, services use the first bot unless you set `config_entry_id`.
- Log messages and the "chat not allowed" notification are in Vietnamese only (the rest of the UI is translated).
- The integration only relies on the APIs described in [Zalo's documentation](https://bot.zaloplatforms.com/docs). If Zalo
  changes its API, an update may be required.

## Upgrading from older versions

From 0.3 onward the configuration has a new shape, so 0.1 and 0.2 setups are **migrated automatically** on startup:
- `mode` becomes the platform (Polling or Webhooks),
- the default chat and the allowed list become *Allowed chat ID* sub-entries.

**A difference to be aware of:** the new version **only receives messages from chats in the allowed list**. Previously an
empty list meant "accept everyone". If yours was empty, add your chats yourself after upgrading.

## Coming from the Telegram bot integration

| Home Assistant Telegram bot | Zalo Bot |
|---|---|
| Platform: Broadcast / Polling / Webhooks | Identical |
| Add allowed chat ID | **Add allowed chat ID** |
| A device and notify entity per chat | Same |
| Update event entity | Same |
| `telegram_bot.send_message` | `zalo_bot.send_message` |
| `telegram_bot.send_photo` | `zalo_bot.send_photo` (URL, camera or file) |
| `telegram_bot.send_voice`, `send_document` | `zalo_bot.send_voice`, `zalo_bot.send_file` |
| `telegram_bot.send_chat_action` | `zalo_bot.send_chat_action` (`typing` only) |
| Events `telegram_text`, `telegram_command`, ... | `zalo_bot_message_received` (a single event; tell messages apart by `event_name` and `text`) |
| Inline buttons, callbacks, message editing | Not available yet |

## Changelog

- **0.6.0**: voice messages (`send_voice`, converted to AAC with ffmpeg) and files (`send_file`); fixed the `DeviceInfo['via_device_id']` warning.
- **0.5.0**: photos from a camera or file with `send_photo` (uploaded straight to Zalo), `send_chat_action` (typing indicator), optional Assist / AI replies per chat.
- **0.4.0**: selectable Markdown / HTML formatting for `send_message`.
- **0.3.x**: rewritten to follow the Telegram bot workflow (platform choice, allowed chat ID sub-entries, Update event,
  diagnostics, target picker); a dedicated dialog for the webhook URL and secret; moved to `via_device_id`; fixed an
  import error and a translation error.
- **0.2.0**: added webhook mode.
- **0.1.x**: first version (polling, `notify`, two send services).

## Contributing and license

Issues and pull requests are welcome. When reporting a bug, please include: your Home Assistant version, the integration
version, the platform you use, and the log lines filtered by `zalo_bot` (with the token, secret and Chat IDs removed).

License: [Apache License 2.0](LICENSE).
