// form for reporting on behalf of a resident who has no smartphone

const PLACES_URL = "/dashboard/api/map-data";
const SUBMIT_URL = "/dashboard/api/assisted-report";
const CASE_PAGE_URL = "/dashboard-b/cases/";
const MAX_PHOTO_SIDE = 1600;

const form = document.getElementById("report-form");
const landmarkSelect = document.getElementById("landmark");
const descriptionInput = document.getElementById("description");
const photoInput = document.getElementById("photo");
const preview = document.getElementById("preview");
const submitButton = document.getElementById("submit");
const result = document.getElementById("result");


// fill the place dropdown from the same list the map uses
async function loadPlaces() {
    const response = await fetch(PLACES_URL);
    const places = await response.json();
    landmarkSelect.innerHTML = "<option value=''>Choose the place</option>";
    for (const place of places) {
        const option = document.createElement("option");
        option.value = place.id;
        option.textContent = place.number + ". " + place.name;
        landmarkSelect.appendChild(option);
    }
}

// make big phone photos small before sending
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

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function showResult(ok, html) {
    result.className = "notice result " + (ok ? "ok" : "error");
    result.innerHTML = html;
    result.hidden = false;
}


photoInput.addEventListener("change", function () {
    const file = photoInput.files[0];
    if (!file) {
        preview.hidden = true;
        return;
    }
    preview.src = URL.createObjectURL(file);
    preview.hidden = false;
});

form.addEventListener("submit", async function (event) {
    event.preventDefault();
    submitButton.disabled = true;
    result.hidden = true;

    try {
        const fields = new FormData();
        fields.append("landmark_id", landmarkSelect.value);
        fields.append("description", descriptionInput.value);

        const picked = photoInput.files[0];
        if (picked) {
            try {
                fields.append("photo", await shrinkPhoto(picked));
            } catch (error) {
                throw new Error("Can't open this photo. Try a JPG or PNG.");
            }
        }

        const response = await fetch(SUBMIT_URL, { method: "POST", body: fields });
        const answer = await response.json();
        if (!response.ok) throw new Error(answer.detail || "Something went wrong.");

        const caseLink = CASE_PAGE_URL + encodeURIComponent(answer.report_id);
        let message = "Report sent for <b>" + escapeHtml(answer.location) + "</b>. "
            + "<a href='" + caseLink + "'>Open case " + escapeHtml(answer.report_id) + "</a>";
        if (answer.has_photo && answer.ai_on) message += "<br>The photo is checked in a few seconds.";
        if (!answer.has_photo) message += "<br>No photo: please set the waste type on the case page so it gets a risk score.";
        showResult(true, message);

        form.reset();
        preview.hidden = true;
    } catch (error) {
        showResult(false, escapeHtml(error.message));
    } finally {
        submitButton.disabled = false;
    }
});

loadPlaces();

// public demo website: no photo uploads, so hide the photo field
fetch("/demo/api/setup").then((response) => response.json()).then((setup) => {
    if (!setup.public) return;
    const field = document.getElementById("photo");
    if (field) field.closest("div").hidden = true;
}).catch(() => {});
