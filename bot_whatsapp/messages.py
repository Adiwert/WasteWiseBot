# every message the bot sends, in english, bahasa malaysia and mandarin.
# to fix the wording, just edit the text here, no need to touch main.py.
# {something} gets filled in by the bot, so keep those as they are.
# replying 0 (or language / bahasa / 语言) at any time brings back the language menu

LANGUAGE_MENU = (
    "Choose your language / Pilih bahasa / 请选择语言:\n\n"
    "1. Bahasa Malaysia\n"
    "2. English\n"
    "3. 中文"
)

LANGUAGE_CODES = {"1": "ms", "2": "en", "3": "zh"}

YES_WORDS = {"yes", "y", "ya", "是", "是的", "好"}
NO_WORDS = {"no", "n", "tidak", "tak", "否", "不", "不是"}
CANCEL_WORDS = {"cancel", "batal", "取消"}
GREETING_WORDS = {"hi", "hello", "start", "hai", "helo", "mula", "你好", "开始"}
LANGUAGE_WORDS = {"0", "language", "bahasa", "语言"}

MESSAGES = {
    "welcome": {
        "en": "Welcome to WasteWise Desa Mentari!\nPlease send a photo of the waste problem.\n\n0 = Change language / Tukar bahasa / 更换语言",
        "ms": "Selamat datang ke WasteWise Desa Mentari!\nSila hantar gambar masalah sampah.\n\n0 = Change language / Tukar bahasa / 更换语言",
        "zh": "欢迎使用 WasteWise Desa Mentari！\n请发送垃圾问题的照片。\n\n0 = Change language / Tukar bahasa / 更换语言",
    },
    "off_topic": {
        "en": "I can only take rubbish reports. Send a photo to start.\n\n0 = Change language / Tukar bahasa / 更换语言",
        "ms": "Saya hanya boleh menerima laporan sampah. Hantar gambar untuk mula.\n\n0 = Change language / Tukar bahasa / 更换语言",
        "zh": "我只能接收垃圾举报。请发送照片开始。\n\n0 = Change language / Tukar bahasa / 更换语言",
    },
    "cancelled": {
        "en": "Report cancelled. Send a photo to start again.",
        "ms": "Laporan dibatalkan. Hantar gambar untuk mula semula.",
        "zh": "举报已取消。请重新发送照片开始。",
    },
    "photo_too_large": {
        "en": "Photo too large. Maximum size is 5 MB.",
        "ms": "Gambar terlalu besar. Saiz maksimum ialah 5 MB.",
        "zh": "照片太大。最大为 5 MB。",
    },
    "wrong_photo_type": {
        "en": "Please upload a JPG or PNG photograph.",
        "ms": "Sila hantar gambar dalam format JPG atau PNG.",
        "zh": "请上传 JPG 或 PNG 格式的照片。",
    },
    "photo_received": {
        "en": "Photo received!\nPlease select the nearest landmark:\n\n{locations}\n\nReply with the location number.",
        "ms": "Gambar diterima!\nSila pilih lokasi yang paling dekat:\n\n{locations}\n\nBalas dengan nombor lokasi.",
        "zh": "已收到照片！\n请选择最近的地点：\n\n{locations}\n\n请回复地点编号。",
    },
    "invalid_location": {
        "en": "Invalid location. Please select a number from 1 to {last}.",
        "ms": "Lokasi tidak sah. Sila pilih nombor dari 1 hingga {last}.",
        "zh": "地点无效。请选择 1 至 {last} 的编号。",
    },
    "confirm": {
        "en": "Please confirm your report.\n\nLocation: {location}\n\nReply YES to submit or NO to cancel.",
        "ms": "Sila sahkan laporan anda.\n\nLokasi: {location}\n\nBalas YA untuk hantar atau TIDAK untuk batal.",
        "zh": "请确认您的举报。\n\n地点：{location}\n\n回复「是」提交，或回复「否」取消。",
    },
    "ask_yes_no": {
        "en": "Please reply YES to confirm or NO to cancel.",
        "ms": "Sila balas YA untuk sahkan atau TIDAK untuk batal.",
        "zh": "请回复「是」确认，或回复「否」取消。",
    },
    "cancelled_at_confirm": {
        "en": "Report cancelled. Send another photo to start again.",
        "ms": "Laporan dibatalkan. Hantar gambar lain untuk mula semula.",
        "zh": "举报已取消。请发送另一张照片重新开始。",
    },
    "submitted": {
        "en": "Report submitted successfully!\n\nReport ID: {report_id}\nLocation: {location}\nStatus: New\n\nThank you for keeping Desa Mentari clean!",
        "ms": "Laporan berjaya dihantar!\n\nID Laporan: {report_id}\nLokasi: {location}\nStatus: Baharu\n\nTerima kasih kerana membantu menjaga kebersihan Desa Mentari!",
        "zh": "举报提交成功！\n\n举报编号：{report_id}\n地点：{location}\n状态：新\n\n感谢您帮助保持 Desa Mentari 的清洁！",
    },
}
