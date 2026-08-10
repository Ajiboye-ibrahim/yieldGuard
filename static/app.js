const form = document.getElementById("yieldGuardForm");
const promptInput = document.getElementById("prompt");
const sendButton = document.getElementById("sendButton");
const clearButton = document.getElementById("clearButton");
const messages = document.getElementById("messages");
const statusBadge = document.getElementById("statusBadge");

function setStatus(text, type = "normal") {
  statusBadge.textContent = text;
  statusBadge.className = "status-badge " + (type === "error" ? "error" : "");
}

function clearMessages() {
  messages.innerHTML = "";
}

function showEmptyState() {
  clearMessages();
  const emptyState = document.createElement("div");
  emptyState.className = "empty-state";
  emptyState.textContent = "YieldGuard's response will appear here.";
  messages.appendChild(emptyState);
}

function addMessage(label, text, type = "normal") {
  const message = document.createElement("article");
  message.className = "message " + type;
  const messageLabel = document.createElement("p");
  messageLabel.className = "message-label";
  messageLabel.textContent = label;
  const container = document.createElement("div");
  container.className = type === "user" ? "message-text" : "formatted-response";
  if (type === "user") {
    container.textContent = text;
  }
  message.append(messageLabel, container);
  messages.appendChild(message);
  return container;
}

class StreamingFormatter {
  constructor(container) {
    this.container = container;
    this.currentBlock = null;
    this.currentList = null;
    this.isNewLine = true;
    this.lineBuffer = "";
  }

  // Helper function to safely parse markdown asterisks into HTML bold tags
  parseMarkdown(text) {
    // Escapes HTML tags to prevent XSS injection, then replaces **text** with <strong>text</strong>
    const escaped = text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
    return escaped.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
  }

  pushChunk(chunk) {
    for (let i = 0; i < chunk.length; i++) {
      const char = chunk[i];
      if (char === "\n") {
        this.flushLineBuffer();
        this.isNewLine = true;
        this.lineBuffer = "";
        this.currentBlock = null;
      } else {
        this.lineBuffer += char;
        if (this.isNewLine) {
          // Check for structured lists at the start of a line
          const trimmed = this.lineBuffer.trimStart();
          const match = trimmed.match(/^\d+\.\s+/);
          if (match) {
            if (!this.currentList) {
              this.currentList = document.createElement("ol");
              this.container.appendChild(this.currentList);
            }
            this.currentBlock = document.createElement("li");
            this.currentList.appendChild(this.currentBlock);
            this.isNewLine = false;
            this.lineBuffer = trimmed.substring(match[0].length);
          } else if (trimmed.length >= 2) {
            // Found standard text, fallback to paragraph tag
            this.currentList = null; // Close current list context
            this.currentBlock = document.createElement("p");
            this.container.appendChild(this.currentBlock);
            this.isNewLine = false;
          }
        }
        // If node is initialized, parse markdown and pipe into innerHTML
        if (this.currentBlock) {
          this.currentBlock.innerHTML = this.parseMarkdown(this.lineBuffer);
        }
      }
    }
  }

  flushLineBuffer() {
    if (this.isNewLine && this.lineBuffer.trim().length > 0) {
      this.currentList = null;
      this.currentBlock = document.createElement("p");
      this.container.appendChild(this.currentBlock);
    }
    if (this.currentBlock) {
      this.currentBlock.innerHTML = this.parseMarkdown(this.lineBuffer);
    }
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const prompt = promptInput.value.trim();
  if (!prompt) {
    setStatus("Missing prompt", "error");
    clearMessages();
    addMessage("Error", "Please type a prompt before sending.", "error");
    return;
  }
  clearMessages();
  addMessage("You", prompt, "user");
  const responseContainer = addMessage("YieldGuard", "", "assistant");
  const formatter = new StreamingFormatter(responseContainer);
  setStatus("YieldGuard is typing...");
  sendButton.disabled = true;
  try {
    const response = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt }),
    });
    if (!response.ok) {
      throw new Error(`HTTP Error status: ${response.status}`);
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    while (true) {
      const { value, done } = await reader.read();
      if (done) {
        // Safe terminal clearance processing remaining bytes
        const finalToken = decoder.decode();
        if (finalToken) formatter.pushChunk(finalToken);
        break;
      }
      const tokenChunk = decoder.decode(value, { stream: true });
      formatter.pushChunk(tokenChunk);
      // Auto scroll container area down smoothly
      messages.scrollTop = messages.scrollHeight;
    }
    formatter.flushLineBuffer();
    setStatus("Done");
  } catch (error) {
    clearMessages();
    addMessage("You", prompt, "user");
    addMessage("Error", error.message, "error");
    setStatus("Error", "error");
  } finally {
    sendButton.disabled = false;
    promptInput.value = "";
    promptInput.focus();
  }
});

promptInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    if (!sendButton.disabled) {
      form.requestSubmit();
    }
  }
});

clearButton.addEventListener("click", () => {
  promptInput.value = "";
  clearMessages();
  setStatus("Ready");
  showEmptyState();
  promptInput.focus();
});
