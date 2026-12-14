// Live demo screen (tech lead).
// Resident phone -> the real bot (/demo/api/chat). The system's own messages (JMB/MC
// alerts, closing messages) are read from each pretend number's inbox. The middle column
// follows one case through the system, step by step.

"use strict";

const $ = (selector, root = document) => root.querySelector(selector);
const solo = location.pathname.endsWith("/resident");
if (solo) document.body.classList.add("solo");

const POLL_MS = 1500;
const STEP_GAP_MS = 380;      // the journey's stations light up one after another
const AUTO_LOCK_MS = 5000;    // the resident puts the phone away after reporting

function pad(n) { return String(n).padStart(2, "0"); }
function clockText(date = new Date()) { return pad(date.getHours()) + ":" + pad(date.getMinutes()); }
function timeOf(iso) { return iso ? iso.replace("T", " ").slice(11, 16) : clockText(); }

function tickClocks() {
    const now = new Date();
    const date = now.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
    document.querySelectorAll(".clock").forEach((el) => { el.textContent = clockText(now); });
    document.querySelectorAll(".lock .date").forEach((el) => { el.textContent = date; });
}
tickClocks();
setInterval(tickClocks, 10000);

async function getJSON(url, options) {
    const response = await fetch(url, options);
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || "Something went wrong (" + response.status + ")");
    return body;
}

// ---------------------------------------------------------------------------
// A phone: lock screen + chat
// ---------------------------------------------------------------------------

class Phone {
    constructor(element, appName) {
        this.el = element;
        this.appName = appName;
        this.chat = $(".chat", element);
        this.lockList = $(".lock-list", element);
        $(".lock", element).addEventListener("click", () => this.unlock());
        $(".power", element).addEventListener("click", () => (this.locked ? this.unlock() : this.lock()));
    }

    get locked() { return this.el.dataset.locked === "true"; }

    lock() {
        this.el.dataset.locked = "true";
        $(".app", this.el).setAttribute("aria-hidden", "true");
        $(".lock", this.el).removeAttribute("aria-hidden");
    }

    unlock(scrollTo) {
        this.el.dataset.locked = "false";
        $(".app", this.el).removeAttribute("aria-hidden");
        $(".lock", this.el).setAttribute("aria-hidden", "true");
        this.lockList.innerHTML = "";
        (scrollTo || this.chat.lastElementChild)?.scrollIntoView({ block: "nearest" });
    }

    scroll() { this.chat.scrollTop = this.chat.scrollHeight; }

    add(who, text, { image = null, at = null, extra = "" } = {}) {
        const bubble = document.createElement("div");
        bubble.className = "msg fresh " + who + (image ? " photo" : "") + (extra ? " " + extra : "");
        if (image) {
            const img = document.createElement("img");
            img.src = image;
            img.alt = "Photo sent";
            bubble.appendChild(img);
        }
        if (text) bubble.appendChild(document.createTextNode(text));
        if (who !== "note") {
            const stamp = document.createElement("time");
            stamp.textContent = timeOf(at);
            bubble.appendChild(stamp);
        }
        this.chat.appendChild(bubble);
        this.scroll();
        return bubble;
    }

    // A notification: on the lock screen when locked, a buzz either way.
    notify(title, body, target) {
        this.el.classList.remove("buzz");
        void this.el.offsetWidth;
        this.el.classList.add("buzz");
        if (!this.locked) return;
        const item = document.createElement("li");
        item.className = "fresh";
        const head = document.createElement("div");
        head.className = "note-app";
        head.innerHTML = "<span>WhatsApp</span><span>now</span>";
        const name = document.createElement("b");
        name.textContent = title;
        const text = document.createElement("p");
        text.textContent = body;
        item.append(head, name, text);
        item.addEventListener("click", (event) => { event.stopPropagation(); this.unlock(target); });
        this.lockList.prepend(item);
    }
}

// ---------------------------------------------------------------------------
// Resident phone
// ---------------------------------------------------------------------------

const resident = new Phone($("#resident-phone"), "WasteWise Desa Mentari");
const jmbPhone = $("#jmb-phone") ? new Phone($("#jmb-phone"), "WasteWise alerts") : null;
let residentNumber = "whatsapp:+60100000001";
let jmbNumber = "whatsapp:+60100000099";
let lockTimer = null;

// each visitor's own pretend number, so two people's chats never mix
// (used on a visitor's phone and on the public website; the laptop demo uses the fixed demo number)
function ownNumber() {
    const fresh = () => "whatsapp:+6010000" + (1000 + Math.floor(Math.random() * 8999));
    try {
        let number = localStorage.getItem("ww-demo-number");
        if (!number) {
            number = fresh();
            localStorage.setItem("ww-demo-number", number);
        }
        return number;
    } catch (error) {
        return fresh();
    }
}
if (solo) residentNumber = ownNumber();

const YES_NO = [
    { test: /\bYES\b/, yes: "Yes", no: "No" },
    { test: /\bYA\b/, yes: "Ya", no: "Tidak" },
    { test: /「是」/, yes: "是", no: "否" },
    { test: /ஆம்/, yes: "ஆம்", no: "இல்லை" },
];

function addChoices(phone, options, two) {
    const box = document.createElement("div");
    box.className = "choices fresh" + (two ? " two" : "");
    options.forEach((option) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = option.label;
        button.addEventListener("click", () => {
            box.querySelectorAll("button").forEach((b) => { b.disabled = true; });
            button.classList.add("picked");
            sendToBot({ message: option.send, shown: option.label });
        });
        box.appendChild(button);
    });
    phone.chat.appendChild(box);
    phone.scroll();
}

function showBotReply(text) {
    resident.add("in", text);
    const numbered = text.split("\n").map((line) => line.match(/^(\d+)\.\s+(.+)$/)).filter(Boolean);
    if (numbered.length >= 2) {
        addChoices(resident, numbered.map((m) => ({ label: m[2], send: m[1] })), false);
        return;
    }
    const yesNo = YES_NO.find((pair) => pair.test.test(text));
    if (yesNo && !/WW-\d/.test(text)) {
        addChoices(resident, [{ label: yesNo.yes, send: yesNo.yes.toLowerCase() }, { label: yesNo.no, send: yesNo.no.toLowerCase() }], true);
    }
}

async function sendToBot({ message = "", sample = "", file = null, shown = "", image = null }) {
    clearTimeout(lockTimer);
    resident.chat.querySelectorAll(".choices button").forEach((b) => { b.disabled = true; });
    if (image) resident.add("out", "", { image });
    else resident.add("out", shown || message);

    const typing = resident.add("in", "typing...", { extra: "typing" });
    const form = new FormData();
    form.append("user_id", residentNumber);
    form.append("message", message);
    if (sample) form.append("sample", sample);
    if (file) form.append("photo", file);
    try {
        const answer = await getJSON("/demo/api/chat", { method: "POST", body: form });
        typing.remove();
        showBotReply(answer.reply);
        if (answer.case) {
            focusCase(answer.case, true);
            refreshStrip();
            lockTimer = setTimeout(() => resident.lock(), AUTO_LOCK_MS);
        }
    } catch (error) {
        typing.remove();
        resident.add("note", "Not sent: " + error.message);
    }
}

$(".composer", resident.el).addEventListener("submit", (event) => {
    event.preventDefault();
    const input = event.target.elements.message;
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    sendToBot({ message: text });
});

// the photo picker stands in for the camera
const tray = $(".tray", resident.el);
let samplesLoaded = false;
$(".attach", resident.el).addEventListener("click", async () => {
    tray.hidden = !tray.hidden;
    if (tray.hidden || samplesLoaded) return;
    samplesLoaded = true;
    const grid = $(".tray-grid", tray);
    for (const sample of await getJSON("/demo/api/samples")) {
        const button = document.createElement("button");
        button.type = "button";
        button.innerHTML = "<img alt=''><span></span>";
        $("img", button).src = sample.url;
        $("span", button).textContent = sample.caption;
        button.addEventListener("click", () => {
            tray.hidden = true;
            sendToBot({ sample: sample.name, image: sample.url });
        });
        grid.appendChild(button);
    }
});
$(".tray-close", tray).addEventListener("click", () => { tray.hidden = true; });
$(".tray-upload input", tray).addEventListener("change", (event) => {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    tray.hidden = true;
    sendToBot({ file, image: URL.createObjectURL(file) });
});

resident.add("note", "Demo chat: replies come from the real bot, but nothing is sent to a real phone.");

// ---------------------------------------------------------------------------
// JMB/MC phone
// ---------------------------------------------------------------------------

const ACTIONS = [
    { action: "assign", label: "Assign to contractor" },
    { action: "escalate", label: "Escalate to MBPJ" },
    { action: "clear", label: "Mark as cleared" },
];
const actionBoxes = {};   // case ref -> [button boxes], so finished cases lock their buttons

function addActions(ref, status) {
    const box = document.createElement("div");
    box.className = "actions fresh";
    ACTIONS.forEach(({ action, label }) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        button.disabled = status === "Resolved";
        button.addEventListener("click", async () => {
            box.querySelectorAll("button").forEach((b) => { b.disabled = true; });
            try {
                await getJSON(`/demo/api/jmb/${ref}/${action}`, { method: "POST" });
                if (action !== "clear") box.querySelectorAll("button").forEach((b) => { b.disabled = b === button; });
                else (actionBoxes[ref] || []).forEach((other) => other.querySelectorAll("button").forEach((b) => { b.disabled = true; }));
                button.classList.add("picked");
                focusCase(ref, false);
                pollInboxes();
            } catch (error) {
                jmbPhone.add("note", error.message);
            }
        });
        box.appendChild(button);
    });
    (actionBoxes[ref] = actionBoxes[ref] || []).push(box);
    jmbPhone.chat.appendChild(box);
    jmbPhone.scroll();
}

if (jmbPhone) {
    jmbPhone.add("note", "Alerts for Desa Mentari arrive here. The buttons are how the JMB/MC answers.");
    $(".composer", jmbPhone.el).addEventListener("submit", async (event) => {
        event.preventDefault();
        const input = event.target.elements.message;
        const text = input.value.trim();
        if (!text) return;
        input.value = "";
        jmbPhone.add("out", text);
        const form = new FormData();
        form.append("user_id", jmbNumber);
        form.append("message", text);
        try {
            const answer = await getJSON("/demo/api/chat", { method: "POST", body: form });
            jmbPhone.add("in", answer.reply);
        } catch (error) {
            jmbPhone.add("note", error.message);
        }
    });
}

// ---------------------------------------------------------------------------
// Inboxes: messages the system sends on its own
// ---------------------------------------------------------------------------

const lastSeen = {};

async function startInbox(number) {
    const first = await getJSON(`/demo/api/inbox?number=${encodeURIComponent(number)}&after=999999999`);
    lastSeen[number] = first.latest;
}

async function readInbox(number, onMessage) {
    if (lastSeen[number] === undefined) return;
    const answer = await getJSON(`/demo/api/inbox?number=${encodeURIComponent(number)}&after=${lastSeen[number]}`);
    for (const message of answer.messages) {
        lastSeen[number] = Math.max(lastSeen[number], message.id);
        onMessage(message);
    }
}

let polling = false;
async function pollInboxes() {
    if (polling) return;
    polling = true;
    try {
        await readInbox(residentNumber, (message) => {
            const bubble = resident.add("in", message.body, { at: message.created_at });
            resident.notify("WasteWise Desa Mentari", message.body, bubble);
        });
        if (jmbPhone) {
            await readInbox(jmbNumber, (message) => {
                const bubble = jmbPhone.add("in", message.body, { at: message.created_at, extra: "alert " + message.kind });
                if (message.kind === "new_case" && message.case) addActions(message.case, message.case_status);
                if (message.kind === "update" && message.case && message.case_status === "Resolved") {
                    (actionBoxes[message.case] || []).forEach((box) => box.querySelectorAll("button").forEach((b) => { b.disabled = true; }));
                }
                const title = message.kind === "hotspot" ? "WasteWise: hotspot" : "WasteWise alerts";
                jmbPhone.notify(title, message.body, bubble);
            });
        }
    } catch (error) {
        // the server is restarting: try again on the next round
    } finally {
        polling = false;
    }
}

// ---------------------------------------------------------------------------
// Middle: one case's journey
// ---------------------------------------------------------------------------

let currentRef = null;
let shownStates = {};
let revealQueue = Promise.resolve();
let ticks = 0;
let lastComplete = false;

function wait(ms) { return new Promise((resolve) => setTimeout(resolve, ms)); }

function stepElement(step) {
    const li = document.createElement("li");
    li.dataset.key = step.key;
    li.innerHTML = "<span class='stop' aria-hidden='true'></span><div class='what'><h3></h3><p class='detail'></p><ul class='notes'></ul></div><span class='when'></span>";
    return li;
}

function paintStep(li, step) {
    li.className = step.state === "stop" ? "done stop-here" : step.state;
    $("h3", li).textContent = step.title;
    $(".detail", li).textContent = step.detail || (step.state === "waiting" ? "Not yet" : "");
    $(".when", li).textContent = step.time || "";
    const notes = $(".notes", li);
    notes.innerHTML = "";
    (step.notes || []).filter(Boolean).forEach((note) => {
        const item = document.createElement("li");
        item.textContent = note;
        notes.appendChild(item);
    });
}

function renderHeader(data) {
    $("#journey-title").textContent = data.ref;
    $("#journey-place").textContent = `${data.place}, reported at ${timeOf(data.created_at)}` +
        (data.duplicate_of ? `. Added to ${data.duplicate_of}` : "");
    const tag = $("#journey-status");
    tag.hidden = false;
    tag.className = "tag tag-" + data.status;
    tag.textContent = data.duplicate_of ? "Merged" : data.status;
    const photos = $("#journey-photos");
    photos.innerHTML = "";
    [[data.photo, "Before"], [data.after_photo, "After"]].forEach(([src, label]) => {
        if (!src) return;
        const figure = document.createElement("figure");
        figure.innerHTML = "<img alt=''><figcaption></figcaption>";
        $("img", figure).src = src;
        $("img", figure).alt = label + " photo of " + data.ref;
        $("figcaption", figure).textContent = label;
        photos.appendChild(figure);
    });
    photos.hidden = !photos.children.length;
    $("#journey-empty").hidden = true;
}

function renderJourney(data, animate) {
    renderHeader(data);
    const list = $("#journey");
    data.steps.forEach((step) => {
        let li = list.querySelector(`[data-key="${step.key}"]`);
        const before = shownStates[step.key];
        if (!li) {
            li = stepElement(step);
            list.appendChild(li);
        }
        const moved = before !== step.state;
        shownStates[step.key] = step.state;
        const lightsUp = animate && moved && (step.state === "done" || step.state === "stop");
        if (!lightsUp) { paintStep(li, step); return; }
        // the orchestrated moment: stations light up one after another
        paintStep(li, { ...step, state: "waiting", detail: before === "active" ? "Checking the photo" : "" });
        revealQueue = revealQueue.then(async () => {
            const through = li.classList.contains("through");
            paintStep(li, step);
            li.classList.toggle("through", through);
            li.classList.add("arrived");
            await wait(STEP_GAP_MS);
            li.classList.remove("arrived");
        });
    });
    // steps that no longer exist (a merged report stops early)
    list.querySelectorAll(":scope > li").forEach((li) => {
        if (!data.steps.some((s) => s.key === li.dataset.key)) li.remove();
    });
    markTravelled(list, data.steps);
}

// the line turns green up to the furthest station the case has reached
function markTravelled(list, steps) {
    let furthest = -1;
    steps.forEach((step, i) => { if (step.state === "done" || step.state === "stop") furthest = i; });
    list.querySelectorAll(":scope > li").forEach((li, i) => li.classList.toggle("through", i < furthest));
}

async function loadJourney(animate) {
    if (!currentRef) return;
    const ref = currentRef;
    try {
        const data = await getJSON(`/demo/api/journey/${ref}`);
        if (ref !== currentRef) return;
        renderJourney(data, animate);
        lastComplete = data.complete;
    } catch (error) {
        // case gone (demo restarted): leave the screen as it is
    }
}

function focusCase(ref, animate) {
    if (!$("#journey")) return;
    if (ref !== currentRef) {
        currentRef = ref;
        shownStates = {};
        $("#journey").innerHTML = "";
        revealQueue = Promise.resolve();
    }
    document.querySelectorAll(".strip .ticket").forEach((t) => t.setAttribute("aria-pressed", String(t.dataset.ref === ref)));
    loadJourney(animate);
}

// ---------------------------------------------------------------------------
// Recent cases strip
// ---------------------------------------------------------------------------

function meter(score, level) {
    const filled = score == null ? 0 : Math.round(score / 10);
    let cells = "";
    for (let i = 0; i < 10; i++) cells += `<i class="${i < filled ? "on" : ""}"></i>`;
    return `<span class="meter" data-level="${level || "None"}" aria-label="Health risk ${score ?? "not scored"}">${cells}</span>`;
}

async function refreshStrip() {
    const row = $("#strip");
    if (!row) return;
    let list;
    try { list = await getJSON("/api/cases"); } catch (error) { return; }
    list.sort((a, b) => (a.created_at < b.created_at ? 1 : -1));
    row.innerHTML = "";
    list.slice(0, 6).forEach((c) => {
        const ticket = document.createElement("button");
        ticket.type = "button";
        ticket.className = "ticket";
        ticket.dataset.ref = c.ref;
        ticket.setAttribute("aria-pressed", String(c.ref === currentRef));
        ticket.innerHTML = `
            <span class="ticket-stub"><span class="ticket-ref"></span><span class="tag tag-${c.status}"></span></span>
            <span class="ticket-body"><span class="place"></span><span class="kind"></span>${meter(c.risk_score, c.risk_level)}</span>`;
        $(".ticket-ref", ticket).textContent = c.ref;
        $(".tag", ticket).textContent = c.status;
        $(".place", ticket).textContent = c.landmark_name;
        $(".kind", ticket).textContent = c.tag_name;
        ticket.addEventListener("click", () => focusCase(c.ref, false));
        row.appendChild(ticket);
    });
    if (!currentRef && list.length) focusCase(list[0].ref, false);
}

// ---------------------------------------------------------------------------
// Start over
// ---------------------------------------------------------------------------

const resetButton = $("#reset");
let resetArmed = null;
resetButton?.addEventListener("click", async () => {
    if (!resetArmed) {
        resetButton.textContent = "Click again to start over";
        resetArmed = setTimeout(() => { resetArmed = null; resetButton.textContent = "Start over"; }, 4000);
        return;
    }
    clearTimeout(resetArmed);
    resetArmed = null;
    resetButton.disabled = true;
    resetButton.textContent = "Starting over";
    try {
        const answer = await getJSON("/demo/api/reset", { method: "POST" });
        Object.keys(lastSeen).forEach((number) => { lastSeen[number] = answer.latest; });
        resident.chat.innerHTML = "";
        resident.unlock();
        resident.add("note", "Demo started over with fresh demo cases. Say hi to begin.");
        if (jmbPhone) {
            jmbPhone.chat.innerHTML = "";
            jmbPhone.lockList.innerHTML = "";
            jmbPhone.lock();
            jmbPhone.add("note", "Alerts for Desa Mentari arrive here.");
        }
        currentRef = null;
        await refreshStrip();
    } finally {
        resetButton.disabled = false;
        resetButton.textContent = "Start over";
    }
});

// ---------------------------------------------------------------------------
// Go
// ---------------------------------------------------------------------------

(async function start() {
    try {
        const setup = await getJSON("/demo/api/setup");
        if (setup.public) residentNumber = ownNumber();
        else if (!solo) residentNumber = setup.resident;
        jmbNumber = setup.jmb;
        if (setup.public) $(".tray-upload", resident.el).hidden = true;   // public site: sample photos only
    } catch (error) { /* keep the defaults */ }
    await Promise.all([startInbox(residentNumber), jmbPhone ? startInbox(jmbNumber) : null].filter(Boolean)).catch(() => {});
    if (jmbPhone) jmbPhone.lock();
    refreshStrip();
    setInterval(pollInboxes, POLL_MS);
    setInterval(() => {
        ticks += 1;
        if (!lastComplete || ticks % 4 === 0) loadJourney(true);
        if (ticks % 4 === 0) refreshStrip();
    }, 1000);
})();
