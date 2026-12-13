// fake whatsapp page, so we can test the bot without real whatsapp or twilio

// "bot" talks to the bot directly (/chat).
// "twilio" sends the same form fields twilio sends and reads the twiml reply, through
// /dev/fake-twilio-webhook (the real bot, minus twilio's signature check)
const MODE = "bot";

const BOT_CHAT_URL = "/chat";
const TWILIO_WEBHOOK_URL = "/dev/fake-twilio-webhook";
const UPLOAD_URL = "/dev/fake-upload";

// messages the system sends on its own (jmb/mc alerts, closing messages) land in a fake inbox.
// pick "JMB/MC phone" in the from menu to see the alerts
const INBOX_URL = "/dev/fake-inbox";
const INBOX_SECONDS = 3;

const chat = document.getElementById("chat");
const form = document.getElementById("send-form");
const messageInput = document.getElementById("message");
const photoInput = document.getElementById("photo");
const senderSelect = document.getElementById("sender");
const sendButton = document.getElementById("send");
const preview = document.getElementById("preview");
const previewImg = document.getElementById("preview-img");
const removePhotoButton = document.getElementById("remove-photo");

// each fake number keeps its own chat, cleared when you reload
const histories = {};
// last inbox message shown for each number (start from "now" so old ones aren't replayed)
const lastInboxId = {};
let inboxStart = null;


function currentTime() {
    return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function drawBubble(message) {
    const bubble = document.createElement("div");
    bubble.className = "bubble " + message.who;

    if (message.imageUrl) {
        const img = document.createElement("img");
        img.src = message.imageUrl;
        bubble.appendChild(img);
    }
    if (message.text) {
        // plain text only, so nobody can sneak html into the chat
        bubble.appendChild(document.createTextNode(message.text));
    }
    const time = document.createElement("span");
    time.className = "time";
    time.textContent = message.time;
    bubble.appendChild(time);

    chat.appendChild(bubble);
    chat.scrollTop = chat.scrollHeight;
}

function addMessage(who, text, imageUrl) {
    addMessageFor(senderSelect.value, who, text, imageUrl);
}

function addMessageFor(sender, who, text, imageUrl) {
    if (!histories[sender]) histories[sender] = [];
    const message = { who: who, text: text, imageUrl: imageUrl, time: currentTime() };
    histories[sender].push(message);
    if (sender === senderSelect.value) drawBubble(message);
}

function showHistory() {
    chat.innerHTML = "";
    const messages = histories[senderSelect.value] || [];
    messages.forEach(drawBubble);
}


// real whatsapp shrinks photos before sending, so we do the same.
// it also turns png and other types into a normal jpg
const MAX_PHOTO_SIDE = 1600;

async function shrinkPhoto(file) {
    const image = await createImageBitmap(file);
    const scale = Math.min(1, MAX_PHOTO_SIDE / Math.max(image.width, image.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(image.width * scale);
    canvas.height = Math.round(image.height * scale);
    canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise(function (done) { canvas.toBlob(done, "image/jpeg", 0.85); });
    return new File([blob], "photo.jpg", { type: "image/jpeg" });
}


// bot mode: send the text and the photo file straight to the bot, it answers in json
async function sendToChatBot(text, file) {
    const data = new FormData();
    data.append("user_id", senderSelect.value);
    data.append("message", text);
    if (file) data.append("photo", file);

    const response = await fetch(BOT_CHAT_URL, { method: "POST", body: data });
    if (!response.ok) throw new Error("Bot error: HTTP " + response.status);
    const answer = await response.json();
    return [answer.reply];
}


// twilio mode: upload the photo first to get a link, then send twilio's fields
async function uploadPhoto(file) {
    const data = new FormData();
    data.append("photo", file);
    const response = await fetch(UPLOAD_URL, { method: "POST", body: data });
    if (!response.ok) throw new Error("Upload failed: " + (await response.text()));
    return await response.json();
}

async function sendLikeTwilio(text, media) {
    const fields = new URLSearchParams();
    fields.append("From", senderSelect.value);
    fields.append("Body", text);
    fields.append("NumMedia", media ? "1" : "0");
    if (media) {
        fields.append("MediaUrl0", media.url);
        fields.append("MediaContentType0", media.content_type);
    }

    const response = await fetch(TWILIO_WEBHOOK_URL, { method: "POST", body: fields });
    if (!response.ok) throw new Error("Bot error: HTTP " + response.status);
    return readTwiml(await response.text());
}

function readTwiml(xmlText) {
    const xml = new DOMParser().parseFromString(xmlText, "application/xml");
    const texts = [];
    for (const message of xml.getElementsByTagName("Message")) {
        const bodyTag = message.getElementsByTagName("Body")[0];
        texts.push((bodyTag || message).textContent.trim());
    }
    return texts;
}


photoInput.addEventListener("change", function () {
    const file = photoInput.files[0];
    if (!file) return;
    previewImg.src = URL.createObjectURL(file);
    preview.hidden = false;
});

function clearPhoto() {
    photoInput.value = "";
    preview.hidden = true;
    previewImg.removeAttribute("src");
}
removePhotoButton.addEventListener("click", clearPhoto);


form.addEventListener("submit", async function (event) {
    event.preventDefault();

    const text = messageInput.value.trim();
    const picked = photoInput.files[0];
    if (!text && !picked) return;

    sendButton.disabled = true;
    try {
        let file = null;
        if (picked) {
            try {
                file = await shrinkPhoto(picked);
            } catch (error) {
                throw new Error("Can't open this photo. Try a JPG or PNG (iPhone HEIC photos only open in Safari).");
            }
        }
        let replies;
        if (MODE === "bot") {
            addMessage("me", text, file ? URL.createObjectURL(file) : null);
            messageInput.value = "";
            clearPhoto();
            replies = await sendToChatBot(text, file);
        } else {
            const media = file ? await uploadPhoto(file) : null;
            addMessage("me", text, media ? media.url : null);
            messageInput.value = "";
            clearPhoto();
            replies = await sendLikeTwilio(text, media);
        }
        replies.forEach(function (reply) { addMessage("bot", reply, null); });
    } catch (error) {
        addMessage("error", error.message, null);
    } finally {
        sendButton.disabled = false;
        messageInput.focus();
    }
});

senderSelect.addEventListener("change", function () {
    showHistory();
    checkInbox();
});


// ---- fake inbox: alerts and closing messages ------------------------------

let inboxBusy = false;

async function checkInbox() {
    if (inboxBusy) return;
    inboxBusy = true;
    const sender = senderSelect.value;
    try {
        if (inboxStart === null) {
            const first = await fetch(INBOX_URL + "?number=" + encodeURIComponent(sender) + "&after=999999999");
            if (!first.ok) return;
            inboxStart = (await first.json()).latest;
        }
        const after = lastInboxId[sender] !== undefined ? lastInboxId[sender] : inboxStart;
        const response = await fetch(INBOX_URL + "?number=" + encodeURIComponent(sender) + "&after=" + after);
        if (!response.ok) return;
        const answer = await response.json();
        lastInboxId[sender] = after;
        for (const message of answer.messages) {
            addMessageFor(sender, "bot", message.body, null);
            lastInboxId[sender] = message.id;
        }
    } catch (error) {
        // server busy or restarting: try again next time
    } finally {
        inboxBusy = false;
    }
}

checkInbox();
setInterval(checkInbox, INBOX_SECONDS * 1000);
