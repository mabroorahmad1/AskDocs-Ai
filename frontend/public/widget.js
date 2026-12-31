/**
 * AskDocs Standalone Shadow-DOM Open-Widget
 * Drop-in embed script for external organization websites (HTML, Next.js, React, WordPress, Shopify).
 */
(function () {
  if (typeof window === "undefined" || typeof document === "undefined") return;

  const currentScriptEl = document.currentScript;

  function boot() {
    // Prevent multiple initializations in single-page apps
    if (window.__ASKDOCS_WIDGET_LOADED__ || document.getElementById("askdocs-shadow-host")) {
      return;
    }
    if (!document.body) {
      if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", boot);
      }
      return;
    }
    window.__ASKDOCS_WIDGET_LOADED__ = true;

    const scriptEl =
      currentScriptEl ||
      document.querySelector("script[data-widget-token]") ||
      document.querySelector("script[src*='widget.js']");

  const widgetToken = scriptEl ? scriptEl.getAttribute("data-widget-token") || "" : "";
  let inferredOrigin = window.location.origin;
  if (scriptEl && scriptEl.src) {
    try {
      inferredOrigin = new URL(scriptEl.src, window.location.href).origin;
    } catch {
      inferredOrigin = window.location.origin;
    }
  }
  const rawApiUrl = (scriptEl && scriptEl.getAttribute("data-api-url")) || inferredOrigin;
  const apiUrl = rawApiUrl.replace(/\/+$/, "");
  const widgetTitle = scriptEl ? scriptEl.getAttribute("data-title") || "AskDocs Assistant" : "AskDocs Assistant";
  const widgetPosition = scriptEl ? scriptEl.getAttribute("data-position") || "right" : "right";

  if (!widgetToken) {
    console.warn("[AskDocs Open-Widget] Missing data-widget-token on script tag.");
  }

  const host = document.createElement("div");
  host.id = "askdocs-shadow-host";
  document.body.appendChild(host);

  const shadow = host.attachShadow({ mode: "open" });

  const style = document.createElement("style");
  style.textContent = `
    @import url("https://fonts.googleapis.com/css2?family=Google+Sans+Flex:wght@400..700&display=swap");

    *, *::before, *::after {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      font-family: "Google Sans Flex", "Google Sans", system-ui, -apple-system, sans-serif;
      -webkit-font-smoothing: antialiased;
    }

    .ad-root {
      position: fixed;
      bottom: 24px;
      ${widgetPosition === "left" ? "left: 24px;" : "right: 24px;"}
      z-index: 2147483647;
      display: flex;
      flex-direction: column;
      align-items: ${widgetPosition === "left" ? "flex-start" : "flex-end"};
    }

    .ad-launcher-btn {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      height: 48px;
      padding: 0 20px 0 16px;
      border-radius: 9999px;
      border: 1px solid rgba(255, 255, 255, 0.12);
      background: #18191f;
      color: #ffffff;
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.22), 0 2px 6px rgba(0, 0, 0, 0.12);
      transition: transform 0.18s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.18s ease, background 0.18s ease;
      user-select: none;
    }

    .ad-launcher-btn:hover {
      transform: translateY(-2px);
      box-shadow: 0 14px 34px rgba(0, 0, 0, 0.28);
      background: #23252d;
    }

    .ad-launcher-btn:active {
      transform: translateY(0) scale(0.97);
    }

    .ad-launcher-icon {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 22px;
      height: 22px;
    }

    .ad-panel {
      width: min(400px, calc(100vw - 32px));
      height: min(580px, calc(100dvh - 56px));
      display: flex;
      flex-direction: column;
      background: #ffffff;
      color: #16171d;
      border: 1px solid #dcdfe6;
      border-radius: 18px;
      overflow: hidden;
      box-shadow: 0 24px 54px rgba(18, 20, 26, 0.22), 0 4px 12px rgba(0, 0, 0, 0.06);
      animation: ad-scale-in 0.22s cubic-bezier(0.16, 1, 0.3, 1) forwards;
      transform-origin: bottom right;
    }

    @keyframes ad-scale-in {
      from {
        opacity: 0;
        transform: scale(0.92) translateY(12px);
      }
      to {
        opacity: 1;
        transform: scale(1) translateY(0);
      }
    }

    .ad-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 14px 18px;
      background: #18191f;
      color: #ffffff;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
      flex-shrink: 0;
    }

    .ad-header-title-box {
      display: flex;
      flex-direction: column;
      gap: 2px;
      overflow: hidden;
    }

    .ad-title {
      font-size: 14px;
      font-weight: 600;
      color: #ffffff;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    .ad-sub {
      font-size: 11px;
      color: #9ba1b0;
      letter-spacing: 0.02em;
    }

    .ad-header-actions {
      display: flex;
      align-items: center;
      gap: 4px;
    }

    .ad-icon-btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 28px;
      height: 28px;
      border-radius: 6px;
      background: transparent;
      border: none;
      color: #c4c8d4;
      cursor: pointer;
      transition: background 0.15s ease, color 0.15s ease;
    }

    .ad-icon-btn:hover {
      background: rgba(255, 255, 255, 0.12);
      color: #ffffff;
    }

    .ad-messages {
      flex: 1;
      overflow-y: auto;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      background: #f8f9fa;
      scroll-behavior: smooth;
    }

    .ad-msg {
      max-width: 88%;
      padding: 12px 15px;
      border-radius: 14px;
      font-size: 13.5px;
      line-height: 1.65;
      overflow-wrap: anywhere;
      word-break: break-word;
    }

    .ad-msg--user {
      align-self: flex-end;
      background: #18191f;
      color: #ffffff;
      border-bottom-right-radius: 4px;
      box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
    }

    .ad-msg--assistant {
      align-self: flex-start;
      background: #ffffff;
      border: 1px solid #e1e4ea;
      color: #16171d;
      border-bottom-left-radius: 4px;
      box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
    }

    .ad-msg--loading {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      color: #697082;
      font-size: 13px;
    }

    .ad-typing-dots {
      display: inline-flex;
      align-items: center;
      gap: 4px;
    }

    .ad-typing-dots span {
      width: 5px;
      height: 5px;
      border-radius: 50%;
      background: #8b92a2;
      animation: ad-bounce 1.2s infinite ease-in-out;
    }

    .ad-typing-dots span:nth-child(2) {
      animation-delay: 0.2s;
    }

    .ad-typing-dots span:nth-child(3) {
      animation-delay: 0.4s;
    }

    @keyframes ad-bounce {
      0%, 80%, 100% {
        transform: scale(0.6);
        opacity: 0.4;
      }
      40% {
        transform: scale(1.1);
        opacity: 1;
      }
    }

    .ad-msg h4 {
      font-size: 14px;
      font-weight: 700;
      margin: 12px 0 6px;
      color: #111318;
    }

    .ad-msg h4:first-child {
      margin-top: 0;
    }

    .ad-msg p {
      margin: 0 0 8px;
    }

    .ad-msg p:last-child {
      margin-bottom: 0;
    }

    .ad-msg ul {
      margin: 6px 0 8px;
      padding-left: 20px;
    }

    .ad-msg ul:last-child {
      margin-bottom: 0;
    }

    .ad-msg li {
      margin-bottom: 5px;
      line-height: 1.6;
    }

    .ad-msg li:last-child {
      margin-bottom: 0;
    }

    .ad-msg strong {
      font-weight: 600;
      color: #111318;
    }

    .ad-composer-wrap {
      position: relative;
      background: #ffffff;
      border-top: 1px solid #e1e4ea;
      padding: 10px 14px;
      flex-shrink: 0;
    }

    .ad-jump-btn {
      position: absolute;
      bottom: calc(100% + 12px);
      left: 50%;
      transform: translateX(-50%);
      z-index: 10;
      display: none;
      align-items: center;
      justify-content: center;
      width: 34px;
      height: 34px;
      border-radius: 9999px;
      background: #ffffff;
      border: 1px solid #cbd0db;
      color: #16171d;
      cursor: pointer;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.12);
      transition: transform 0.15s ease, background 0.15s ease;
    }

    .ad-jump-btn:hover {
      transform: translateX(-50%) translateY(-2px);
      background: #f4f5f8;
    }

    .ad-jump-btn--visible {
      display: inline-flex;
    }

    .ad-form {
      display: flex;
      align-items: center;
      gap: 8px;
      background: #f4f5f8;
      border: 1px solid #dcdfe6;
      border-radius: 10px;
      padding: 4px 6px 4px 12px;
      transition: border-color 0.18s ease, box-shadow 0.18s ease;
    }

    .ad-form:focus-within {
      border-color: #18191f;
      background: #ffffff;
      box-shadow: 0 0 0 2px rgba(24, 25, 31, 0.12);
    }

    .ad-input {
      flex: 1;
      height: 34px;
      border: none;
      background: transparent;
      font-size: 13.5px;
      color: #16171d;
      outline: none;
    }

    .ad-input::placeholder {
      color: #8b92a2;
    }

    .ad-input:disabled {
      color: #a8aebc;
    }

    .ad-send-btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 32px;
      height: 32px;
      border-radius: 8px;
      border: none;
      background: #18191f;
      color: #ffffff;
      cursor: pointer;
      transition: opacity 0.15s ease, transform 0.15s ease;
      flex-shrink: 0;
    }

    .ad-send-btn:hover:not(:disabled) {
      transform: scale(1.04);
      background: #23252d;
    }

    .ad-send-btn:disabled {
      opacity: 0.35;
      cursor: not-allowed;
    }

    @media (max-width: 480px) {
      .ad-root {
        bottom: 0;
        right: 0;
        left: 0;
        align-items: stretch;
      }
      .ad-launcher-btn {
        margin: 16px;
        align-self: flex-end;
      }
      .ad-panel {
        width: 100vw;
        height: min(600px, 94dvh);
        border-radius: 20px 20px 0 0;
        border-bottom: none;
      }
    }
  `;
  shadow.appendChild(style);

  const root = document.createElement("div");
  root.className = "ad-root";
  shadow.appendChild(root);

  const DEFAULT_GREETING = "Hi! How can I help you today?";
  const greetingRegex =
    /^\s*(?:hi|hello|hey|hi there|hello there|hey there|greetings|good\s+(?:morning|afternoon|evening)|howdy|salam|assalam(?:\s*o\s*alaikum|u\s*alaikum)?)[\s!.?]*$/i;
  const preambleRegex =
    /^\s*(?:based on|according to)\s+(?:the\s+)?(?:provided\s+|uploaded\s+|session\s+)?(?:documents?|passages?|text|context|sources?|information)\s*[,:-]\s*/i;

  function escapeHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatInline(text) {
    return escapeHtml(text).replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  }

  function renderMarkdownHtml(raw) {
    let cleaned = String(raw || "").trim();

    // 1. Strip trailing references/citations sections
    cleaned = cleaned.replace(
      /(?:\n+\s*(?:###?\s*(?:References?|Sources?)|(?:\*\*)?(?:References?|Sources?)(?:\*\*)?:?)\s*)?(?:\n+\s*\[\d+\][^\n]+)+$/i,
      ""
    );

    // 2. Strip preamble
    cleaned = cleaned.replace(preambleRegex, "");
    if (cleaned.length > 0 && /^[a-z]/.test(cleaned)) {
      cleaned = cleaned.charAt(0).toUpperCase() + cleaned.slice(1);
    }

    // 3. Strip bracketed citations like [1], [2]
    cleaned = cleaned
      .replace(/\s*\[\d+\]/g, "")
      .replace(/\s+([.,;:!?])/g, "$1")
      .replace(/(?<!\n)\s*(#{1,6}\s+)/g, "\n\n$1")
      .replace(/(#{1,6})\s+\*\*([^*]+)\*\*\s*\*\s+/g, "$1 $2\n\n- ")
      .replace(/(#{1,6})\s+\*\*([^*]+)\*\*\s+(?=\S)/g, "$1 $2\n\n")
      .replace(/^(#{1,6})\s+\*\*([^*]+)\*\*\s*$/gm, "$1 $2")
      .replace(/(?<=[.!?:])\s+[*-]\s+(?=\*\*|[A-Z])/g, "\n- ")
      .replace(/\s+\*\s+(\*\*[^*]+\*\*)/g, "\n- $1")
      .replace(/^\*\s+/gm, "- ");

    const lines = cleaned.split("\n");
    const htmlParts = [];
    let inList = false;

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i].trim();
      if (!line) {
        if (inList) {
          htmlParts.push("</ul>");
          inList = false;
        }
        continue;
      }
      const headingMatch = line.match(/^#{1,6}\s+(.+)$/);
      if (headingMatch) {
        if (inList) {
          htmlParts.push("</ul>");
          inList = false;
        }
        htmlParts.push(`<h4>${formatInline(headingMatch[1])}</h4>`);
        continue;
      }
      const listMatch = line.match(/^[-*]\s+(.+)$/);
      if (listMatch) {
        if (!inList) {
          htmlParts.push("<ul>");
          inList = true;
        }
        htmlParts.push(`<li>${formatInline(listMatch[1])}</li>`);
        continue;
      }
      if (inList) {
        htmlParts.push("</ul>");
        inList = false;
      }
      htmlParts.push(`<p>${formatInline(line)}</p>`);
    }
    if (inList) {
      htmlParts.push("</ul>");
    }
    return htmlParts.join("");
  }

  // Icons
  const CHAT_ICON = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`;
  const CLOSE_ICON = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`;
  const JUMP_ICON = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/></svg>`;
  const SEND_ICON = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/></svg>`;

  let isOpen = false;
  let isLoading = false;
  const messages = [
    {
      role: "assistant",
      content: DEFAULT_GREETING,
    },
  ];

  function render() {
    root.innerHTML = "";

    if (!isOpen) {
      const launcherBtn = document.createElement("button");
      launcherBtn.className = "ad-launcher-btn";
      launcherBtn.setAttribute("aria-label", "Open knowledge assistant chat");
      launcherBtn.innerHTML = `
        <span class="ad-launcher-icon">${CHAT_ICON}</span>
        <span>AskDocs</span>
      `;
      launcherBtn.onclick = () => {
        isOpen = true;
        render();
        const freshInput = shadow.querySelector(".ad-input");
        if (freshInput) freshInput.focus();
      };
      root.appendChild(launcherBtn);
      return;
    }

    const panel = document.createElement("div");
    panel.className = "ad-panel";

    // Header
    const head = document.createElement("div");
    head.className = "ad-header";

    const titleBox = document.createElement("div");
    titleBox.className = "ad-header-title-box";
    const titleEl = document.createElement("div");
    titleEl.className = "ad-title";
    titleEl.textContent = widgetTitle;
    const subEl = document.createElement("div");
    subEl.className = "ad-sub";
    subEl.textContent = "Verified Knowledge Base";
    titleBox.appendChild(titleEl);
    titleBox.appendChild(subEl);

    const actionsBox = document.createElement("div");
    actionsBox.className = "ad-header-actions";

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "ad-icon-btn";
    closeBtn.setAttribute("aria-label", "Close chat widget");
    closeBtn.title = "Close";
    closeBtn.innerHTML = CLOSE_ICON;
    closeBtn.onclick = () => {
      isOpen = false;
      render();
    };
    actionsBox.appendChild(closeBtn);

    head.appendChild(titleBox);
    head.appendChild(actionsBox);
    panel.appendChild(head);

    // Messages container
    const msgList = document.createElement("div");
    msgList.className = "ad-messages";

    messages.forEach((m) => {
      const item = document.createElement("div");
      item.className = `ad-msg ad-msg--${m.role}`;
      if (m.role === "assistant") {
        item.innerHTML = renderMarkdownHtml(m.content);
      } else {
        item.textContent = m.content;
      }
      msgList.appendChild(item);
    });

    if (isLoading) {
      const loadingItem = document.createElement("div");
      loadingItem.className = "ad-msg ad-msg--assistant ad-msg--loading";
      loadingItem.innerHTML = `
        <span class="ad-typing-dots">
          <span></span><span></span><span></span>
        </span>
        <span class="ad-loading-text">Searching verified sources...</span>
      `;
      msgList.appendChild(loadingItem);
    }

    panel.appendChild(msgList);

    // Composer container
    const composerWrap = document.createElement("div");
    composerWrap.className = "ad-composer-wrap";

    // Floating Jump to Bottom Button
    const jumpBtn = document.createElement("button");
    jumpBtn.type = "button";
    jumpBtn.className = "ad-jump-btn";
    jumpBtn.setAttribute("aria-label", "Jump to bottom");
    jumpBtn.title = "Jump to bottom";
    jumpBtn.innerHTML = JUMP_ICON;
    jumpBtn.onclick = () => {
      msgList.scrollTo({ top: msgList.scrollHeight, behavior: "smooth" });
    };

    msgList.onscroll = () => {
      const scrolledUp =
        msgList.scrollHeight - msgList.scrollTop - msgList.clientHeight > 48;
      jumpBtn.classList.toggle("ad-jump-btn--visible", scrolledUp);
    };

    const form = document.createElement("form");
    form.className = "ad-form";

    const input = document.createElement("input");
    input.type = "text";
    input.maxLength = 500;
    input.className = "ad-input";
    input.placeholder = "Ask a question about our documents...";
    input.disabled = isLoading;
    input.setAttribute("aria-label", "Type your question");

    const sendBtn = document.createElement("button");
    sendBtn.type = "submit";
    sendBtn.className = "ad-send-btn";
    sendBtn.disabled = isLoading || !input.value.trim();
    sendBtn.setAttribute("aria-label", "Send question");
    sendBtn.innerHTML = SEND_ICON;

    input.oninput = () => {
      sendBtn.disabled = isLoading || !input.value.trim();
    };

    form.onsubmit = async (e) => {
      e.preventDefault();
      const q = input.value.trim();
      if (!q || isLoading) return;

      if (!widgetToken) {
        messages.push({ role: "user", content: q });
        messages.push({
          role: "assistant",
          content: "Widget token is missing. Please check the embed script configuration.",
        });
        input.value = "";
        render();
        return;
      }

      messages.push({ role: "user", content: q });
      input.value = "";

      if (greetingRegex.test(q)) {
        messages.push({ role: "assistant", content: DEFAULT_GREETING });
        render();
        return;
      }

      isLoading = true;
      render();

      let coldStartTimer = setTimeout(() => {
        const loadingText = shadow.querySelector(".ad-loading-text");
        if (loadingText) {
          loadingText.textContent = "Connecting to AskDocs server...";
        }
      }, 4500);

      try {
        const res = await fetch(`${apiUrl}/api/v1/widget/ask`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Accept": "application/json",
          },
          body: JSON.stringify({ widget_token: widgetToken, question: q }),
        });

        clearTimeout(coldStartTimer);

        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          const detailMsg = Array.isArray(errData.detail)
            ? errData.detail[0] && errData.detail[0].msg
            : typeof errData.detail === "string"
              ? errData.detail
              : "";
          throw new Error(
            errData.message || detailMsg || `Server responded with status ${res.status}`
          );
        }

        const data = await res.json();
        messages.push({
          role: "assistant",
          content: data.answer || "I could not find an answer in the provided documents.",
        });
      } catch (err) {
        clearTimeout(coldStartTimer);
        const errMsg =
          err instanceof Error && err.message && err.message !== "Failed to fetch"
            ? err.message
            : "Unable to reach the knowledge assistant. Please verify your connection or try again shortly.";
        messages.push({
          role: "assistant",
          content: errMsg,
        });
      } finally {
        isLoading = false;
        render();
        const freshInput = shadow.querySelector(".ad-input");
        if (freshInput) freshInput.focus();
      }
    };

    form.appendChild(input);
    form.appendChild(sendBtn);
    composerWrap.appendChild(jumpBtn);
    composerWrap.appendChild(form);
    panel.appendChild(composerWrap);
    root.appendChild(panel);

    // Scroll to bottom
    setTimeout(() => {
      msgList.scrollTop = msgList.scrollHeight;
    }, 10);
  }

    render();
  }

  if (document.readyState === "loading" && !document.body) {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
