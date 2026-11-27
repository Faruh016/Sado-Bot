import asyncio
import glob
import logging
import os
import random
import re
import tempfile

import aiohttp  # aiogram bilan birga o'rnatiladi
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

load_dotenv()

# ---- Tashqi kutubxonalar (video -> qo'shiq aniqlash uchun) ----
# pip install aiogram yt-dlp shazamio python-dotenv
# Kompyuterda ffmpeg ham o'rnatilgan bo'lishi kerak.
try:
    import yt_dlp
    from yt_dlp.utils import download_range_func
except ImportError:  # yt-dlp bo'lmasa bot baribir ishlayveradi
    yt_dlp = None

try:
    from shazamio import Shazam
except ImportError:
    Shazam = None

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("TOKEN")
bot = Bot(token=TOKEN)
dp = Dispatcher()

# =====================================================================
#                          MA'LUMOTLAR BAZASI
#  Qo'shiqlarni o'zingiz osongina tahrirlashingiz mumkin.
# =====================================================================

# --- Jahon estradasi ---
WORLD = {
    "Ed Sheeran": ["Shape of You", "Perfect", "Thinking Out Loud"],
    "Michael Jackson": ["Billie Jean", "Thriller", "Beat It"],
    "Queen": ["Bohemian Rhapsody", "We Will Rock You", "Don't Stop Me Now"],
    "The Weeknd": ["Blinding Lights", "Save Your Tears", "Starboy"],
    "Adele": ["Rolling in the Deep", "Someone Like You", "Hello"],
    "Eminem": ["Lose Yourself", "Without Me", "Love the Way You Lie"],
    "Dua Lipa": ["Levitating", "Don't Start Now", "New Rules"],
    "Coldplay": ["Yellow", "Viva la Vida", "Fix You"],
    "Billie Eilish": ["bad guy", "Ocean Eyes", "lovely"],
    "Imagine Dragons": ["Believer", "Thunder", "Radioactive"],
    "Rihanna": ["Diamonds", "Umbrella", "We Found Love"],
    "Bruno Mars": ["Uptown Funk", "Just the Way You Are", "That's What I Like"],
}

# --- O'zbek estradasi ---
UZBEK = {
    "Sevara Nazarxon": ["Yor-yor", "Ulug'imsan Vatanim"],
    "Yulduz Usmonova": ["Muhabbat", "Oqibat"],
    "Shahzoda": ["Layli va Majnun", "Qaynona"],
    "Ozodbek Nazarbekov": ["Mendirman o'sha", "Kuygan ko'ngil"],
    "Jahongir Otajonov": ["Ayol", "Jingalamo"],
    "Rayhon": ["Baxtli bo'laman", "Yuragim"],
    "Munisa Rizayeva": ["Sekin-asta", "Yomg'ir"],
    "Ulug'bek Rahmatullayev": ["Bemor", "Qirmizi olma"],
    "Sherali Jo'rayev": ["O'zbegim", "Birinchi muhabbatim"],
    "Konsta": ["Odamlar nima deydi", "Havo"],
}

ARTISTS = {"world": WORLD, "uzbek": UZBEK}
CATEGORY_TITLES = {
    "world": "🌍 Jahon estradasi",
    "uzbek": "🇺🇿 O'zbek estradasi",
}

# --- Mashhur musiqalar (umumiy ro'yxat) ---
POPULAR = [
    "Ed Sheeran — Shape of You",
    "The Weeknd — Blinding Lights",
    "Queen — Bohemian Rhapsody",
    "Dua Lipa — Levitating",
    "Imagine Dragons — Believer",
    "Sevara Nazarxon — Yor-yor",
    "Shahzoda — Layli va Majnun",
    "Ozodbek Nazarbekov — Mendirman o'sha",
]

# --- Janrlar ---
GENRES = {
    "Pop": {
        "info": "Ommabop, ohangdor va esda qoladigan qo'shiqlar janri.",
        "artists": ["Dua Lipa", "Ed Sheeran", "Bruno Mars", "Rihanna"],
    },
    "Rock": {
        "info": "Gitara, barabanlar va kuchli vokalga asoslangan janr.",
        "artists": ["Queen", "Imagine Dragons", "Coldplay"],
    },
    "Hip-Hop / Rap": {
        "info": "Ritmik o'qish (rep) va bit asosidagi janr.",
        "artists": ["Eminem"],
    },
    "Lo-Fi / Electronic": {
        "info": "Sokin bitlar, elektron tovushlar — o'qish va ishlash uchun ideal.",
        "artists": ["The Weeknd", "Billie Eilish"],
    },
    "O'zbek estradasi": {
        "info": "Milliy ohanglar va zamonaviy aranjirovka uyg'unligi.",
        "artists": ["Sevara Nazarxon", "Shahzoda", "Rayhon", "Ozodbek Nazarbekov"],
    },
    "Klassik / Milliy": {
        "info": "Shashmaqom, doira va dutor ohanglari — o'zbek musiqasining ildizi.",
        "artists": ["Sherali Jo'rayev"],
    },
}

# --- Pleylistlar ---
PLAYLISTS = {
    "📚 Ishlash va o'qish": [
        "Coldplay — Fix You",
        "Adele — Someone Like You",
        "Billie Eilish — lovely",
        "Ed Sheeran — Perfect",
    ],
    "🏋️ Mashg'ulot (Workout)": [
        "Eminem — Lose Yourself",
        "Imagine Dragons — Believer",
        "The Weeknd — Blinding Lights",
        "Queen — Don't Stop Me Now",
    ],
    "🌙 Dam olish": [
        "Ed Sheeran — Thinking Out Loud",
        "Billie Eilish — Ocean Eyes",
        "Sevara Nazarxon — Yor-yor",
        "Yulduz Usmonova — Muhabbat",
    ],
    "🎉 Bayram va to'y": [
        "Bruno Mars — Uptown Funk",
        "Dua Lipa — Levitating",
        "Shahzoda — Layli va Majnun",
        "Ozodbek Nazarbekov — Mendirman o'sha",
    ],
    "🚗 Yo'l uchun": [
        "Queen — Bohemian Rhapsody",
        "Coldplay — Viva la Vida",
        "Michael Jackson — Beat It",
        "Rihanna — Umbrella",
    ],
}

# --- Musiqa haqida ---
MUSIC_FACTS = [
    "Musiqa miyaning ko'p qismini bir vaqtda faollashtiradi: eshitish, "
    "hissiyot va xotira markazlarini.",
    "Sekin ohanglar (60–80 BPM) yurak urishini tinchlantirishga yordam beradi.",
    "Gitara dunyodagi eng ommabop cholg'u asboblaridan biri.",
    "Doira, dutor, tanbur va rubob — o'zbek milliy cholg'ulari.",
    "Shashmaqom — Buxoroda shakllangan klassik musiqa turkumi bo'lib, "
    "YUNESKO ro'yxatiga kiritilgan.",
    "Musiqa tinglash kayfiyatni ko'tarishi va stressni kamaytirishi mumkin.",
]

ABOUT_TEXT = (
    "🎤 <b>Musiqa haqida</b>\n\n"
    "Musiqa — ohang, ritm va hissiyotlar uyg'unligi. U kayfiyatni ko'taradi, "
    "xotiralarni uyg'otadi va ilhom beradi.\n\n"
    "<b>Musiqaning asosiy elementlari:</b>\n"
    "• Ohang (melodiya)\n"
    "• Ritm va temp (BPM)\n"
    "• Garmoniya\n"
    "• Tembr (tovush rangi)\n\n"
    "Pastdagi tugmalar orqali qiziqarli faktlar va musiqa tarixini ko'ring."
)

HISTORY_TEXT = (
    "📜 <b>Qisqacha tarix</b>\n\n"
    "• <b>Qadimgi davr:</b> musiqa marosim va rivoyatlar bilan bog'liq bo'lgan.\n"
    "• <b>O'rta asrlar:</b> Sharqda Forobiy kabi allomalar musiqa nazariyasini "
    "yozib qoldirgan.\n"
    "• <b>XX asr:</b> radio, plastinka va kino musiqani ommalashtirdi.\n"
    "• <b>Bugun:</b> streaming va ijtimoiy tarmoqlar har kim uchun musiqa "
    "yaratish va tinglash imkonini beradi."
)

# =====================================================================
#                              KLAVIATURA
# =====================================================================

button1 = KeyboardButton(text="🎵 Musiqalar")
button2 = KeyboardButton(text="🎸 Janrlar")
button3 = KeyboardButton(text="🎧 Pleylistlar")
button4 = KeyboardButton(text="🎤 Musiqa haqida")
button5 = KeyboardButton(text="🔎 Qo'shiqni topish")

keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [button1, button2],
        [button3, button4],
        [button5],
    ],
    resize_keyboard=True,
)


def kb_music_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔥 Mashhur", callback_data="pop")],
            [InlineKeyboardButton(text="🌍 Jahon estradasi", callback_data="cat:world")],
            [InlineKeyboardButton(text="🇺🇿 O'zbek estradasi", callback_data="cat:uzbek")],
            [InlineKeyboardButton(text="🎲 Tasodifiy qo'shiq", callback_data="random")],
        ]
    )


def kb_artists(cat: str) -> InlineKeyboardMarkup:
    names = list(ARTISTS[cat].keys())
    rows = []
    for i in range(0, len(names), 2):
        rows.append(
            [
                InlineKeyboardButton(text=n, callback_data=f"art:{cat}:{names.index(n)}")
                for n in names[i : i + 2]
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Orqaga", callback_data="music")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_back(data: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅️ Orqaga", callback_data=data)]]
    )


def kb_genres() -> InlineKeyboardMarkup:
    names = list(GENRES.keys())
    rows = [
        [InlineKeyboardButton(text=n, callback_data=f"genre:{i}")]
        for i, n in enumerate(names)
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_playlists() -> InlineKeyboardMarkup:
    names = list(PLAYLISTS.keys())
    rows = [
        [InlineKeyboardButton(text=n, callback_data=f"pl:{i}")]
        for i, n in enumerate(names)
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_about() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💡 Qiziqarli fakt", callback_data="fact")],
            [InlineKeyboardButton(text="📜 Tarix", callback_data="history")],
        ]
    )


# =====================================================================
#                        VIDEODAN QO'SHIQ ANIQLASH
# =====================================================================

URL_RE = re.compile(
    r"(https?://\S+"
    r"|(?:www\.|m\.|vm\.|vt\.)?(?:youtube\.com|youtu\.be|instagram\.com|tiktok\.com"
    r"|facebook\.com|fb\.watch|twitter\.com|x\.com|vk\.com)/?\S*)",
    re.IGNORECASE,
)
MAX_SECONDS = 25  # videoning boshidan shuncha soniya tahlil qilinadi


def _download_audio(url: str, folder: str) -> str:
    """Videodan audio qismini yuklab oladi (bloklovchi funksiya)."""
    opts = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(folder, "audio.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "download_ranges": download_range_func(None, [(0, MAX_SECONDS)]),
        "force_keyframes_at_cuts": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "128",
            }
        ],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    files = glob.glob(os.path.join(folder, "audio.*"))
    if not files:
        raise RuntimeError("Audio yuklab olinmadi")
    return files[0]


async def _recognize(path: str) -> dict:
    shazam = Shazam()
    if hasattr(shazam, "recognize"):
        return await shazam.recognize(path)
    return await shazam.recognize_song(path)  # eski versiyalar uchun


async def _recognize_shazam(path: str):
    """Shazamio orqali aniqlaydi. (nom, ijrochi, havola) yoki None."""
    if Shazam is None:
        return None
    result = await _recognize(path)
    track = result.get("track") if result else None
    if not track:
        return None
    return track.get("title"), track.get("subtitle"), track.get("url")


async def _recognize_audd(path: str):
    """AudD orqali aniqlaydi (zaxira). (nom, ijrochi, havola) yoki None."""
    token = os.getenv("AUDD_TOKEN")
    if not token:
        return None
    form = aiohttp.FormData()
    form.add_field("api_token", token)
    with open(path, "rb") as f:
        form.add_field("file", f, filename=os.path.basename(path))
        timeout = aiohttp.ClientTimeout(total=60)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post("https://api.audd.io/", data=form) as resp:
                data = await resp.json(content_type=None)
    res = data.get("result") if isinstance(data, dict) else None
    if not res:
        return None
    return res.get("title"), res.get("artist"), res.get("song_link")


async def identify_from_url(url: str):
    """(nom, ijrochi, havola) qaytaradi yoki None.
    Avval shazamio, topilmasa yoki xato bersa AudD sinab ko'riladi."""
    loop = asyncio.get_running_loop()
    with tempfile.TemporaryDirectory() as tmp:
        path = await loop.run_in_executor(None, _download_audio, url, tmp)

        try:
            found = await _recognize_shazam(path)
            if found:
                return found
        except Exception as e:
            logging.warning("Shazamio xato berdi: %s", e)

        try:
            return await _recognize_audd(path)
        except Exception as e:
            logging.warning("AudD xato berdi: %s", e)
            return None


# =====================================================================
#                              KOMANDALAR
# =====================================================================


@dp.message(Command("start"))
async def start(message: Message):
    await message.answer(
        "Assalomu alaykum! Musiqa botiga xush kelibsiz! 🎵\n\n"
        "Men sizga qo'shiqlar, janrlar va pleylistlar topishda yordam beraman. "
        "Shuningdek, <b>video havolasini</b> (YouTube, Instagram, TikTok va h.k.) "
        "yuborsangiz, undagi qo'shiqni topib beraman.\n\n"
        "Kerakli bo'limni tanlang:",
        reply_markup=keyboard,
        parse_mode="HTML",
    )


@dp.message(Command("help"))
async def help_command(message: Message):
    await message.answer(
        "Botdan foydalanish:\n"
        "• Pastdagi tugmalardan bo'lim tanlang\n"
        "• Video havolasini yuboring — qo'shiq nomini topaman\n\n"
        "/start — bosh menyu\n/help — yordam",
        reply_markup=keyboard,
    )


# =====================================================================
#                         ASOSIY TUGMALAR
# =====================================================================


@dp.message(F.text == "🎵 Musiqalar")
async def music_list(message: Message):
    await message.answer(
        "🎵 <b>Musiqalar</b>\nBo'limni tanlang:",
        reply_markup=kb_music_menu(),
        parse_mode="HTML",
    )


@dp.message(F.text == "🎸 Janrlar")
async def genres(message: Message):
    await message.answer(
        "🎸 <b>Janrlar</b>\nQiziqqan janringizni tanlang:",
        reply_markup=kb_genres(),
        parse_mode="HTML",
    )


@dp.message(F.text == "🎧 Pleylistlar")
async def playlists(message: Message):
    await message.answer(
        "🎧 <b>Pleylistlar</b>\nKayfiyatingizga mosini tanlang:",
        reply_markup=kb_playlists(),
        parse_mode="HTML",
    )


@dp.message(F.text == "🎤 Musiqa haqida")
async def about_music(message: Message):
    await message.answer(ABOUT_TEXT, reply_markup=kb_about(), parse_mode="HTML")


@dp.message(F.text == "🔎 Qo'shiqni topish")
async def find_song_hint(message: Message):
    await message.answer(
        "Video havolasini yuboring (YouTube, Instagram, TikTok...). "
        "Men videodagi qo'shiq nomini va ijrochisini aniqlayman. 🔎"
    )


# =====================================================================
#                       INLINE TUGMALAR (CALLBACK)
# =====================================================================


@dp.callback_query(F.data == "music")
async def cb_music(call: CallbackQuery):
    await call.message.edit_text(
        "🎵 <b>Musiqalar</b>\nBo'limni tanlang:",
        reply_markup=kb_music_menu(),
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(F.data == "pop")
async def cb_popular(call: CallbackQuery):
    text = "🔥 <b>Mashhur musiqalar</b>\n\n" + "\n".join(
        f"{i}. {s}" for i, s in enumerate(POPULAR, 1)
    )
    await call.message.edit_text(text, reply_markup=kb_back("music"), parse_mode="HTML")
    await call.answer()


@dp.callback_query(F.data == "random")
async def cb_random(call: CallbackQuery):
    cat = random.choice(list(ARTISTS))
    artist = random.choice(list(ARTISTS[cat]))
    song = random.choice(ARTISTS[cat][artist])
    await call.message.edit_text(
        f"🎲 Sizga tavsiya:\n\n<b>{artist} — {song}</b>",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🎲 Yana", callback_data="random")],
                [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="music")],
            ]
        ),
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(F.data.startswith("cat:"))
async def cb_category(call: CallbackQuery):
    cat = call.data.split(":")[1]
    await call.message.edit_text(
        f"{CATEGORY_TITLES[cat]}\nIjrochini tanlang:",
        reply_markup=kb_artists(cat),
    )
    await call.answer()


@dp.callback_query(F.data.startswith("art:"))
async def cb_artist(call: CallbackQuery):
    _, cat, idx = call.data.split(":")
    artist = list(ARTISTS[cat].keys())[int(idx)]
    songs = ARTISTS[cat][artist]
    text = f"🎤 <b>{artist}</b>\n\n" + "\n".join(f"• {s}" for s in songs)
    await call.message.edit_text(
        text, reply_markup=kb_back(f"cat:{cat}"), parse_mode="HTML"
    )
    await call.answer()


@dp.callback_query(F.data.startswith("genre:"))
async def cb_genre(call: CallbackQuery):
    name = list(GENRES.keys())[int(call.data.split(":")[1])]
    g = GENRES[name]
    text = (
        f"🎸 <b>{name}</b>\n{g['info']}\n\n<b>Ijrochilar:</b>\n"
        + "\n".join(f"• {a}" for a in g["artists"])
    )
    await call.message.edit_text(
        text, reply_markup=kb_back("genres"), parse_mode="HTML"
    )
    await call.answer()


@dp.callback_query(F.data == "genres")
async def cb_genres_back(call: CallbackQuery):
    await call.message.edit_text(
        "🎸 <b>Janrlar</b>\nQiziqqan janringizni tanlang:",
        reply_markup=kb_genres(),
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(F.data.startswith("pl:"))
async def cb_playlist(call: CallbackQuery):
    name = list(PLAYLISTS.keys())[int(call.data.split(":")[1])]
    text = f"<b>{name}</b>\n\n" + "\n".join(
        f"{i}. {s}" for i, s in enumerate(PLAYLISTS[name], 1)
    )
    await call.message.edit_text(
        text, reply_markup=kb_back("playlists"), parse_mode="HTML"
    )
    await call.answer()


@dp.callback_query(F.data == "playlists")
async def cb_playlists_back(call: CallbackQuery):
    await call.message.edit_text(
        "🎧 <b>Pleylistlar</b>\nKayfiyatingizga mosini tanlang:",
        reply_markup=kb_playlists(),
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(F.data == "fact")
async def cb_fact(call: CallbackQuery):
    await call.message.edit_text(
        "💡 <b>Qiziqarli fakt</b>\n\n" + random.choice(MUSIC_FACTS),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="💡 Yana", callback_data="fact")],
                [InlineKeyboardButton(text="⬅️ Orqaga", callback_data="about")],
            ]
        ),
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(F.data == "history")
async def cb_history(call: CallbackQuery):
    await call.message.edit_text(
        HISTORY_TEXT, reply_markup=kb_back("about"), parse_mode="HTML"
    )
    await call.answer()


@dp.callback_query(F.data == "about")
async def cb_about_back(call: CallbackQuery):
    await call.message.edit_text(ABOUT_TEXT, reply_markup=kb_about(), parse_mode="HTML")
    await call.answer()


# =====================================================================
#                    VIDEO HAVOLASI -> QO'SHIQ NOMI
# =====================================================================


@dp.message(F.text.regexp(URL_RE, search=True))
async def handle_link(message: Message):
    if yt_dlp is None or (Shazam is None and not os.getenv("AUDD_TOKEN")):
        await message.answer(
            "Qo'shiq aniqlash uchun kutubxonalar o'rnatilmagan.\n"
            "Terminalda: pip install yt-dlp shazamio\n"
            "va kompyuterda ffmpeg o'rnatilgan bo'lishi kerak."
        )
        return

    url = URL_RE.search(message.text).group(0)
    if not url.lower().startswith("http"):
        url = "https://" + url
    wait = await message.answer("⏳ Video tahlil qilinmoqda, biroz kuting...")

    try:
        result = await identify_from_url(url)
    except Exception as e:
        logging.exception("Aniqlashda xato: %s", e)
        await wait.edit_text(
            "❌ Videoni yuklab bo'lmadi. Havola ochiq (private emas) ekanini "
            "tekshiring yoki boshqa havola yuboring."
        )
        return

    if not result:
        await wait.edit_text(
            "😕 Qo'shiqni aniqlay olmadim. Videoda musiqa aniq eshitilmayotgan "
            "bo'lishi mumkin."
        )
        return

    title, artist, link = result
    text = f"✅ <b>Topildi!</b>\n\n🎵 Qo'shiq: <b>{title}</b>\n🎤 Ijrochi: <b>{artist}</b>"
    if link:
        text += f'\n\n🔗 <a href="{link}">Shazam\'da ochish</a>'
    await wait.edit_text(text, parse_mode="HTML")


# =====================================================================
#                          NOMA'LUM XABARLAR
# =====================================================================


@dp.message()
async def unknown(message: Message):
    await message.answer(
        "Kechirasiz, bu xabarni tushunmadim. "
        "Menyudagi tugmalardan foydalaning yoki video havolasini yuboring.",
        reply_markup=keyboard,
    )


# =====================================================================
#                          BOTNI ISHGA TUSHIRISH
# =====================================================================


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())