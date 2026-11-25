// Fake WhatsApp page.
// Sends the bot exactly the same form fields Twilio's webhook sends,
// so the bot can't tell whether a message came from here or from real WhatsApp.

// ---- Settings -------------------------------------------------------------
// Where messages are sent. TEMPORARY: points at the placeholder echo bot.
// When the real bot exists, change this one line (e.g. to "/whatsapp/webhook").
const WEBHOOK_URL = "/dev/temp-echo-webhook";
const UPLOAD_URL = "/dev/fake-upload";

// ---- Page elements --------------------------------------------------------
const chat = document.getElementById("chat");
const form = document.getElementById("send-form");
const messageInput = document.getElementById("message");
const photoInput = document.getElementById("photo");
const senderSelect = document.getElementById("sender");
const sendButton = document.getElementById("send");
const preview = document.getElementById("preview");
const previewImg = document.getElementById("preview-img");
const removePhotoButton = document.getElementById("remove-photo");

// Each fake number gets its own chat history (kept in memory only,
// so it's cleared when you reload the page).
// Example: { "whatsapp:+60100000001": [ {who: "me", text: "hi", imageUrl: null, time: "10:30"} ] }
const histories = {};

// ---- Showing messages -----------------------------------------------------

function currentTime() {
    return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

// Draws one bubble. who = "me", "bot" or "error".
function drawBubble(message) {
    const bubble = document.createElement("div");
    bubble.className = "bubble " + message.who;

    if (message.imageUrl) {
        const img = document.createElement("img");
        img.src = message.imageUrl;
        bubble.appendChild(img);
    }
    if (message.text) {
        // textContent (not innerHTML) so message text can never inject HTML
        bubble.appendChild(document.createTextNode(message.text));
    }
    const time = document.createElement("span");
    time.className = "time";
    time.textContent = message.time;
    bubble.appendChild(time);

    chat.appendChild(bubble);
    chat.scrollTop = chat.scrollHeight; // scroll to newest message
}

// Saves a message in the current number's history and draws it.
function addMessage(who, text, imageUrl) {
    const sender = senderSelect.value;
    if (!histories[sender]) histories[sender] = [];
    const message = { who: who, text: text, imageUrl: imageUrl, time: currentTime() };
    histories[sender].push(message);
    drawBubble(message);
}

// Redraws the whole chat when you switch fake number.
function showHistory() {
    chat.innerHTML = "";
    const messages = histories[senderSelect.value] || [];
    messages.forEach(drawBubble);
}

// ---- Talking to the server ------------------------------------------------

// Step 1 (photos only): upload the file, get back a local URL.
async function uploadPhoto(file) {
    const data = new FormData();
    data.append("photo", file);
    const response = await fetch(UPLOAD_URL, { method: "POST", body: data });
    if (!response.ok) throw new Error("Upload failed: " + (await response.text()));
    return await response.json(); // { url: "...", content_type: "image/jpeg" }
}

// Step 2: send the Twilio-style fields to the bot, form-encoded.
async function sendToBot(body, media) {
    const fields = new URLSearchParams(); // URLSearchParams = form-encoded, like Twilio
    fields.append("From", senderSelect.value);
    fields.append("Body", body);
    fields.append("NumMedia", media ? "1" : "0");
    if (media) {
        fields.append("MediaUrl0", media.url);
        fields.append("MediaContentType0", media.content_type);
    }

    const response = await fetch(WEBHOOK_URL, { method: "POST", body: fields });
    if (!response.ok) throw new Error("Bot error: HTTP " + response.status);
    return await response.text(); // TwiML (XML) text
}

// Reads the bot's TwiML reply and returns the text of each <Message>.
// DOMParser is built into the browser, no library needed.
function readTwiml(xmlText) {
    const xml = new DOMParser().parseFromString(xmlText, "application/xml");
    const messages = xml.getElementsByTagName("Message");
    const texts = [];
    for (const message of messages) {
        // A <Message> may contain a <Body> tag, or just plain text
        const bodyTag = message.getElementsByTagName("Body")[0];
        texts.push((bodyTag || message).textContent.trim());
    }
    return texts;
}

// ---- Photo preview --------------------------------------------------------

photoInput.addEventListener("change", function () {
    const file = photoInput.files[0];
    if (!file) return;
    previewImg.src = URL.createObjectURL(file); // local preview, nothing uploaded yet
    preview.hidden = false;
});

function clearPhoto() {
    photoInput.value = "";
    preview.hidden = true;
    previewImg.removeAttribute("src");
}
removePhotoButton.addEventListener("click", clearPhoto);

// Sending 

form.addEventListener("submit", async function (event) {
    event.preventDefault(); // stop the browser reloading the page

    const text = messageInput.value.trim();
    const file = photoInput.files[0];
    if (!text && !file) return; // nothing to send

    sendButton.disabled = true;
    try {
        let media = null;
        if (file) media = await uploadPhoto(file);

        addMessage("me", text, media ? media.url : null);
        messageInput.value = "";
        clearPhoto();

        const twiml = await sendToBot(text, media);
        const replies = readTwiml(twiml);
        replies.forEach(function (reply) { addMessage("bot", reply, null); });
    } catch (error) {
        addMessage("error", error.message, null);
    } finally {
        sendButton.disabled = false;
        messageInput.focus();
    }
});

senderSelect.addEventListener("change", showHistory);
