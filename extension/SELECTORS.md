# EcoLabel — ChatGPT DOM Selectors (`chatgpt.com`)

All selectors are kept in one `SELECTORS` object at the top of `extension/content.js`. Each slot is an ordered fallback list so `content.js` works across both signed-in and logged-out ChatGPT layouts.

| Slot | Ordered selector fallbacks | Status |
|---|---|---|
| `promptBox` | `#prompt-textarea`, `textarea[name="prompt"]`, `#mobile-composer-prompt`, `form [contenteditable="true"]`, `div[role="textbox"]`, `form textarea` | Logged-out (`#mobile-composer-prompt` / `textarea[name="prompt"]`) observed in handoff; signed-in `#prompt-textarea` / `contenteditable` kept first. |
| `sendButton` | `button[data-testid="send-button"]`, `button[aria-label="Send prompt"]`, `button[aria-label="Send message"]`, `form button[type="submit"]` | Logged-out `button[aria-label="Send message"][type="submit"]` observed; signed-in `data-testid="send-button"` kept first. |
| `stopButton` | `button[data-testid="stop-button"]`, `button[aria-label="Stop streaming"]`, `button[aria-label*="Stop"]` | Standard signed-in candidates; fallback idle timer (2 s no mutation) ends measurement even if stop button selector changes. |
| `assistantMsg` | `[data-message-author-role="assistant"]`, `[data-turn="assistant"]`, `[data-testid^="conversation-turn"] [data-message-author-role="assistant"]`, `article[data-turn="assistant"]` | Standard signed-in candidates. |
| `modelSwitcher` | `[data-testid="model-switcher-dropdown-button"]`, `button[aria-haspopup="menu"][aria-label*="model" i]`, `header button[aria-haspopup="menu"]` | If mode text is ambiguous, user can override `Auto / Instant / Thinking / Extended` inside the EcoLabel widget. |
| `thoughtRegex` | `/Thought for\s+(\d+)\s*(?:s|sec|seconds?)\b/i` | Parses thinking duration to resolve `Auto` mode after reply. |

> **To confirm on your signed-in account (T02):** paste `scripts/t02_probe.js` into Chrome DevTools Console on a signed-in `chatgpt.com` tab and update the first entry of any slot in `SELECTORS` if needed.
