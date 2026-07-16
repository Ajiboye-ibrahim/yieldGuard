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
  // FIXED: No character escapes so the user background styling maps cleanly
  message.className = "message " + type;

  const messageLabel = document.createElement("p");
  messageLabel.className = "message-label";
  messageLabel.textContent = label;

  const messageText = document.createElement("p");
  messageText.className = "message-text";
  messageText.textContent = text;

  message.append(messageLabel, messageText);
  messages.appendChild(message);
  return messageText;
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
  if (!text) return;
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
      // FIXED: Safely read the clean string value out of group capture index 1
      appendInlineMarkdown(heading, headingMatch[1]);
      container.appendChild(heading);
      return;
    }

    const bulletMatch = line.match(/^[-*•]\s+(.+)$/);
    if (bulletMatch) {
      appendParagraph(container, paragraphLines);
      appendList(container, numberedItems, true);
      // FIXED: Safely read the clean string value out of group capture index 1
      bulletItems.push(bulletMatch[1]);
      return;
    }

    const numberedMatch = line.match(/^\d+\.\s+(.+)$/);
    if (numberedMatch) {
      appendParagraph(container, paragraphLines);
      appendList(container, bulletItems);
      // FIXED: Safely read the clean string value out of group capture index 1
      numberedItems.push(numberedMatch[1]);
      return;
    }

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

// --- SUBMIT HANDLING STREAM READER GATEWAY ---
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

  const responseTextBox = addMessage("YieldGuard", "");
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
    let completeResponseText = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      const tokenChunk = decoder.decode(value, { stream: true });
      completeResponseText += tokenChunk;

      responseTextBox.textContent = completeResponseText;
      messages.scrollTop = messages.scrollHeight;
    }

    const formattedDiv = formatResponseText(completeResponseText);
    responseTextBox.replaceWith(formattedDiv);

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
  setStatus("Ready");
  showEmptyState();
  promptInput.focus();
});
