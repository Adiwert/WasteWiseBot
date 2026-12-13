# every message the bot sends, in english, bahasa malaysia, mandarin and tamil.
# to fix the wording, just edit the text here, no need to touch main.py.
# {something} gets filled in by the bot, so keep those as they are.
# replying 0 (or language / bahasa / 语言 / மொழி) at any time brings back the language menu
#
# TRANSLATION CHECK (literature lead): the tamil text, and the bm/chinese text for
# "not_rubbish" and "closing", were added by the tech lead during integration and
# still need a native speaker to check them before demo day.

LANGUAGE_MENU = (
    "Choose your language / Pilih bahasa / 请选择语言 / மொழியைத் தேர்ந்தெடுக்கவும்:\n\n"
    "1. Bahasa Malaysia\n"
    "2. English\n"
    "3. 中文\n"
    "4. தமிழ்"
)

LANGUAGE_CODES = {"1": "ms", "2": "en", "3": "zh", "4": "ta"}

YES_WORDS = {"yes", "y", "ya", "是", "是的", "好", "ஆம்", "ஆமா"}
NO_WORDS = {"no", "n", "tidak", "tak", "否", "不", "不是", "இல்லை"}
CANCEL_WORDS = {"cancel", "batal", "取消", "ரத்து"}
GREETING_WORDS = {"hi", "hello", "start", "hai", "helo", "mula", "你好", "开始", "வணக்கம்"}
LANGUAGE_WORDS = {"0", "language", "bahasa", "语言", "மொழி"}

CHANGE_LANGUAGE = "0 = Change language / Tukar bahasa / 更换语言 / மொழி"

MESSAGES = {
    "welcome": {
        "en": "Welcome to WasteWise Desa Mentari!\nPlease send a photo of the waste problem.\n\n" + CHANGE_LANGUAGE,
        "ms": "Selamat datang ke WasteWise Desa Mentari!\nSila hantar gambar masalah sampah.\n\n" + CHANGE_LANGUAGE,
        "zh": "欢迎使用 WasteWise Desa Mentari！\n请发送垃圾问题的照片。\n\n" + CHANGE_LANGUAGE,
        "ta": "WasteWise Desa Mentari-க்கு வரவேற்கிறோம்!\nகுப்பைப் பிரச்சினையின் புகைப்படத்தை அனுப்பவும்.\n\n" + CHANGE_LANGUAGE,
    },
    "off_topic": {
        "en": "I can only take rubbish reports. Send a photo to start.\n\n" + CHANGE_LANGUAGE,
        "ms": "Saya hanya boleh menerima laporan sampah. Hantar gambar untuk mula.\n\n" + CHANGE_LANGUAGE,
        "zh": "我只能接收垃圾举报。请发送照片开始。\n\n" + CHANGE_LANGUAGE,
        "ta": "நான் குப்பை புகார்களை மட்டுமே ஏற்க முடியும். தொடங்க ஒரு புகைப்படத்தை அனுப்பவும்.\n\n" + CHANGE_LANGUAGE,
    },
    "cancelled": {
        "en": "Report cancelled. Send a photo to start again.",
        "ms": "Laporan dibatalkan. Hantar gambar untuk mula semula.",
        "zh": "举报已取消。请重新发送照片开始。",
        "ta": "புகார் ரத்து செய்யப்பட்டது. மீண்டும் தொடங்க ஒரு புகைப்படத்தை அனுப்பவும்.",
    },
    "photo_too_large": {
        "en": "Photo too large. Maximum size is 5 MB.",
        "ms": "Gambar terlalu besar. Saiz maksimum ialah 5 MB.",
        "zh": "照片太大。最大为 5 MB。",
        "ta": "புகைப்படம் மிகப் பெரியது. அதிகபட்ச அளவு 5 MB.",
    },
    "wrong_photo_type": {
        "en": "Please upload a JPG or PNG photograph.",
        "ms": "Sila hantar gambar dalam format JPG atau PNG.",
        "zh": "请上传 JPG 或 PNG 格式的照片。",
        "ta": "தயவுசெய்து JPG அல்லது PNG புகைப்படத்தை அனுப்பவும்.",
    },
    "photo_received": {
        "en": "Photo received!\nPlease select the nearest landmark:\n\n{locations}\n\nReply with the location number.",
        "ms": "Gambar diterima!\nSila pilih lokasi yang paling dekat:\n\n{locations}\n\nBalas dengan nombor lokasi.",
        "zh": "已收到照片！\n请选择最近的地点：\n\n{locations}\n\n请回复地点编号。",
        "ta": "புகைப்படம் கிடைத்தது!\nஅருகிலுள்ள இடத்தைத் தேர்ந்தெடுக்கவும்:\n\n{locations}\n\nஇடத்தின் எண்ணைப் பதிலாக அனுப்பவும்.",
    },
    "invalid_location": {
        "en": "Invalid location. Please select a number from 1 to {last}.",
        "ms": "Lokasi tidak sah. Sila pilih nombor dari 1 hingga {last}.",
        "zh": "地点无效。请选择 1 至 {last} 的编号。",
        "ta": "தவறான இடம். 1 முதல் {last} வரையிலான எண்ணைத் தேர்ந்தெடுக்கவும்.",
    },
    "confirm": {
        "en": "Please confirm your report.\n\nLocation: {location}\n\nReply YES to submit or NO to cancel.",
        "ms": "Sila sahkan laporan anda.\n\nLokasi: {location}\n\nBalas YA untuk hantar atau TIDAK untuk batal.",
        "zh": "请确认您的举报。\n\n地点：{location}\n\n回复「是」提交，或回复「否」取消。",
        "ta": "உங்கள் புகாரை உறுதிப்படுத்தவும்.\n\nஇடம்: {location}\n\nசமர்ப்பிக்க ஆம் (YES) அல்லது ரத்து செய்ய இல்லை (NO) என்று பதிலளிக்கவும்.",
    },
    "ask_yes_no": {
        "en": "Please reply YES to confirm or NO to cancel.",
        "ms": "Sila balas YA untuk sahkan atau TIDAK untuk batal.",
        "zh": "请回复「是」确认，或回复「否」取消。",
        "ta": "உறுதிப்படுத்த ஆம் (YES) அல்லது ரத்து செய்ய இல்லை (NO) என்று பதிலளிக்கவும்.",
    },
    "cancelled_at_confirm": {
        "en": "Report cancelled. Send another photo to start again.",
        "ms": "Laporan dibatalkan. Hantar gambar lain untuk mula semula.",
        "zh": "举报已取消。请发送另一张照片重新开始。",
        "ta": "புகார் ரத்து செய்யப்பட்டது. மீண்டும் தொடங்க வேறு புகைப்படத்தை அனுப்பவும்.",
    },
    "submitted": {
        "en": "Report submitted successfully!\n\nReport ID: {report_id}\nLocation: {location}\nStatus: New\n\nThank you for keeping Desa Mentari clean!",
        "ms": "Laporan berjaya dihantar!\n\nID Laporan: {report_id}\nLokasi: {location}\nStatus: Baharu\n\nTerima kasih kerana membantu menjaga kebersihan Desa Mentari!",
        "zh": "举报提交成功！\n\n举报编号：{report_id}\n地点：{location}\n状态：新\n\n感谢您帮助保持 Desa Mentari 的清洁！",
        "ta": "புகார் வெற்றிகரமாகச் சமர்ப்பிக்கப்பட்டது!\n\nபுகார் எண்: {report_id}\nஇடம்: {location}\nநிலை: புதியது\n\nDesa Mentari-ஐச் சுத்தமாக வைத்திருக்க உதவியதற்கு நன்றி!",
    },
    # Gemini says the photo shows no rubbish problem (and is sure about it)
    "not_rubbish": {
        "en": "This photo doesn't seem to show a rubbish problem. Please send a clear photo of the rubbish.",
        "ms": "Gambar ini nampaknya tidak menunjukkan masalah sampah. Sila hantar gambar sampah yang jelas.",
        "zh": "这张照片似乎没有显示垃圾问题。请发送一张清楚的垃圾照片。",
        "ta": "இந்தப் புகைப்படத்தில் குப்பைப் பிரச்சினை தெரியவில்லை. குப்பையின் தெளிவான புகைப்படத்தை அனுப்பவும்.",
    },
    # sent to the resident when the jmb/mc closes their case with an after-photo
    "closing": {
        "en": "Update on your report {report_id} ({location}): the JMB/MC has cleared it. Thank you for helping keep Desa Mentari clean!",
        "ms": "Makluman untuk laporan {report_id} ({location}): JMB/MC telah membersihkannya. Terima kasih kerana membantu menjaga kebersihan Desa Mentari!",
        "zh": "您的举报 {report_id}（{location}）有更新：JMB/MC 已经清理完毕。感谢您帮助保持 Desa Mentari 的清洁！",
        "ta": "உங்கள் புகார் {report_id} ({location}) பற்றிய தகவல்: JMB/MC அதைச் சுத்தம் செய்துவிட்டது. Desa Mentari-ஐச் சுத்தமாக வைத்திருக்க உதவியதற்கு நன்றி!",
    },
}
