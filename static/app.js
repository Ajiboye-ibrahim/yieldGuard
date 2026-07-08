const form = document.getElementById("yieldGuardForm");
const promptInput = document.getElementById("prompt");
const sendButton = document.getElementById("sendButton");
const clearButton = document.getElementById("clearButton");
const messages = document.getElementById("messages");
const statusBadge = document.getElementById("statusBadge");

function setStatus(text, type = "normal") {
  statusBadge.textContent = text;
  statusBadge.classList.toggle("error", type === "error");
}

function clearMessages() {
  messages.innerHTML = ""; //n
}

function showEmptyState() {
  clearMessages();
  const emptyState = document.createElement("div");
  emptyState.className = "empty-state";
  emptyState.textContent =
    "Your prompt and YieldGUard's response will appear here."; //response
  messages.appendChild(emptyState);
}

function addMessage(label, text, type = "normal") {
  const message = document.createElement("article");
  message.className = `message ${type}`;

  const messageLabel = document.createElement("p");
  messageLabel.className = "message-label";
  messageLabel.textContent = label;

  const messageText = document.createElement("p");
  messageText.className = "message-text";
  messageText.textContent = text;

  message.append(messageLabel, messageText);
  messages.appendChild(message);
}

function addFormattedMessage(label, text) {
  const message = document.createElement("article");
  message.className = "message";

  const messageLabel = document.createElement("p");
  messageLabel.className = "message-label";
  messageLabel.textContent = label;

  message.append(messageLabel, formatResponseText(text));
  messages.appendChild(message);
}

function appendParagraph(container, lines) {
  if (!lines.length) return;

  const paragraph = document.createElement("p");
  appendInlineMarkdown(paragraph, lines.join(" "));
  container.appendChild(paragraph);
  lines.length = 0;
}

function appendList(container, items, ordered = false) {
  if (!items.length) return;

  const list = document.createElement(ordered ? "ol" : "ul");

  items.forEach((item) => {
    const listItem = document.createElement("li");
    appendInlineMarkdown(listItem, item);
    list.appendChild(listItem);
  });

  container.appendChild(list);
  items.length = 0;
}

function appendCodeBlock(container, lines) {
  const pre = document.createElement("pre");
  const code = document.createElement("code");
  code.textContent = lines.join("\n");
  pre.appendChild(code);
  container.appendChild(pre);
}

function appendInlineMarkdown(parent, text) {
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let lastIndex = 0;
  let match;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parent.appendChild(
        document.createTextNode(text.slice(lastIndex, match.index)),
      );
    }

    const token = match[0];
    const element = token.startsWith("**")
      ? document.createElement("strong")
      : document.createElement("code");

    element.textContent = token.startsWith("**")
      ? token.slice(2, -2)
      : token.slice(1, -1);

    parent.appendChild(element);
    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < text.length) {
    parent.appendChild(document.createTextNode(text.slice(lastIndex)));
  }
}

function formatResponseText(text) {
  const container = document.createElement("div");
  container.className = "formatted-response";

  const paragraphLines = [];
  const bulletItems = [];
  const numberedItems = [];
  const codeLines = [];
  let insideCodeBlock = false;

  text.split("\n").forEach((rawLine) => {
    const line = rawLine.trim();

    if (line.startsWith("```")) {
      if (insideCodeBlock) {
        appendCodeBlock(container, codeLines);
        codeLines.length = 0;
        insideCodeBlock = false;
      } else {
        appendParagraph(container, paragraphLines);
        appendList(container, bulletItems);
        appendList(container, numberedItems, true);
        insideCodeBlock = true;
      }
      return;
    }

    if (insideCodeBlock) {
      codeLines.push(rawLine);
      return;
    }

    if (!line) {
      appendParagraph(container, paragraphLines);
      appendList(container, bulletItems);
      appendList(container, numberedItems, true);
      return;
    }

    const headingMatch = line.match(/^#{1,3}\s+(.+)$/);
    if (headingMatch) {
      appendParagraph(container, paragraphLines);
      appendList(container, bulletItems);
      appendList(container, numberedItems, true);

      const heading = document.createElement("h3");
      appendInlineMarkdown(heading, headingMatch[1]);
      container.appendChild(heading);
      return;
    }

    const bulletMatch = line.match(/^[-*•]\s+(.+)$/);
    if (bulletMatch) {
      appendParagraph(container, paragraphLines);
      appendList(container, numberedItems, true);
      bulletItems.push(bulletMatch[1]);
      return;
    }

    const numberedMatch = line.match(/^\d+\.\s+(.+)$/);
    if (numberedMatch) {
      appendParagraph(container, paragraphLines);
      appendList(container, bulletItems);
      numberedItems.push(numberedMatch[1]);
      return;
    }

    appendList(container, bulletItems);
    appendList(container, numberedItems, true);
    paragraphLines.push(line);
  });

  appendParagraph(container, paragraphLines);
  appendList(container, bulletItems);
  appendList(container, numberedItems, true);

  if (insideCodeBlock && codeLines.length) {
    appendCodeBlock(container, codeLines);
  }

  if (!container.children.length) {
    const fallback = document.createElement("p");
    fallback.textContent = text;
    container.appendChild(fallback);
  }

  return container;
}

async function askGemini(prompt) {
  const response = await fetch("/api/generate", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ prompt }),
  });

  let data = {};
  try {
    data = await response.json();
  } catch (error) {
    data = {};
  }

  if (!response.ok) {
    const message =
      data?.detail || data?.error?.message || "The request failed.";
    throw new Error(message);
  }

  const text = data.text?.trim();

  if (!text) {
    throw new Error("YieldGuard returned a response, but no text was found.");
  }

  return text;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const prompt = promptInput.value.trim();

  clearMessages();

  if (!prompt) {
    setStatus("Missing prompt", "error");
    addMessage(
      "Error",
      "Please type a prompt before sending it to YieldGuard.",
      "error",
    );
    return;
  }

  addMessage("You", prompt, "user");
  addMessage("YieldGuard", "Thinking...");
  setStatus("Loading");
  sendButton.disabled = true;

  try {
    const reply = await askGemini(prompt);
    clearMessages();
    addMessage("You", prompt, "user");
    addFormattedMessage("YieldGuard", reply);
    setStatus("Done");
  } catch (error) {
    clearMessages();
    addMessage("You", prompt, "user");
    addMessage("Error", error.message, "error");
    setStatus("Error", "error");
  } finally {
    sendButton.disabled = false;
  }
});

clearButton.addEventListener("click", () => {
  promptInput.value = "";
  setStatus("Ready");
  showEmptyState();
  promptInput.focus();
});
