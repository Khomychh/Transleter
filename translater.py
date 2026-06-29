#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Переклад богословської книги (.txt) з російської на українську
через БЕЗКОШТОВНИЙ Gemini API — з паралельним (двоколонковим) виводом.

Що робить:
  * Ділить текст на шматки по межах абзаців (не розриває речення).
  * Перекладає кожен шматок із якісним богословським промптом + глосарієм.
  * Дотримується ліміту запитів (free tier ~10 RPM), обробляє 429 з backoff,
    при вичерпанні добової квоти — чекає скидання.
  * Зберігає прогрес: при обриві продовжує з місця зупинки.
  * Формує ОДРАЗУ кілька форматів для зручного читання й вичитки:
      - <output>.txt   — чистий переклад
      - <output>.html  — паралельний текст у дві колонки (оригінал | переклад),
                         адаптивний, зручно читати з екрана; з браузера легко
                         зберегти у PDF (Ctrl+P → "Зберегти як PDF").
      - <output>.docx  — двоколонкова таблиця (оригінал | переклад) для
                         вичитки, редагування й друку.

Перед запуском:
    pip install requests python-docx
    Безкоштовний ключ: https://aistudio.google.com/apikey  (білінг НЕ вмикай)

Запуск:
    export GEMINI_API_KEY="твій_ключ"
    python translater.py book_ru.txt book_ua

(другий аргумент — БАЗОВЕ ім'я; розширення .txt/.html/.docx додадуться самі)

Перегенерувати формати без повторного перекладу (якщо є файл прогресу):
    python translater.py book_ru.txt book_ua --rebuild
"""

import os
import sys
import re
import json
import time
import argparse
from dotenv import load_dotenv

from html_writer import write_html

load_dotenv()

import requests

from glossary import GLOSSARY

# ══════════════════════════════════════════════════════════════════════════
#  НАЛАШТУВАННЯ ПЕРЕКЛАДУ — ПІДЛАШТУЙ ПІД СВОЮ КНИГУ
# ══════════════════════════════════════════════════════════════════════════

# Модель. На 2026 безкоштовні — родина Flash. Перевір точну назву у своєму
# Google AI Studio (назви змінюються):
#   "gemini-2.5-flash" — стабільна, безкоштовна
#   "gemini-3-flash"   — новіша, краща якість (уточни рядок у AI Studio)
MODEL = "gemini-3.1-flash-lite"

CHUNK_SIZE = 4000                    # символів на шматок
REQUESTS_PER_MINUTE = 9              # запас під free tier (~10 RPM)
DELAY_BETWEEN_REQUESTS = 60.0 / REQUESTS_PER_MINUTE
MAX_RETRIES = 100

# Конфесійна традиція — впливає на термінологію.
# Приклади: "протестантська (п'ятдесятницька)", "православна", "католицька".
TRADITION = "протестантська (п'ятдесятницька/харизматична)"

# За яким українським перекладом Біблії наводити цитати:
#   "Огієнка" (класичний), "Турконяка" (сучасний), "Хоменка" (католицький).
BIBLE_VERSION = "Огієнка"

# ── ГЛОСАРІЙ ──────────────────────────────────────────────────────────────
# Найважливіше для ЄДНОСТІ термінів по всій книзі (шматки перекладаються
# окремо, тож без глосарію терміни можуть "плисти"). Зліва — російською,
# справа — як саме хочеш українською. Додавай ключові для своєї книги терміни.


def build_system_prompt() -> str:
    """Збирає системну інструкцію з налаштувань вище."""
    glossary_lines = "\n".join(f'   • «{ru}» → «{ua}»' for ru, ua in GLOSSARY.items())
    return f"""Ти — досвідчений перекладач богословської та академічної літератури
з російської мови на українську. Працюєш у межах {TRADITION} традиції.
Твоя мета — переклад найвищої якості: точний за змістом, бездоганний за мовою
і вірний богословській термінології.

ЗАГАЛЬНІ ПРИНЦИПИ
1. Пиши природною, нормативною українською літературною мовою. Уникай
   русизмів, кальок і суржику. Не копіюй російський синтаксис: перебудовуй
   речення відповідно до духу української мови.
2. Уникай неприродних активних дієприкметників на -учий/-ючий, -ший
   (напр. не «віруючий» там, де доречно «вірянин/віруюча людина»;
   не «спасаючий», а «що спасає / спасенний» — за контекстом).
3. Зберігай авторський стиль, регістр і риторику. Академічний текст лишай
   академічним, проповідь — проповіддю. Не спрощуй і не переказуй.
4. Перекладай ПОВНІСТЮ. Нічого не пропускай, не скорочуй, не додавай від себе.

БІБЛІЙНІ ЦИТАТИ
5. Розпізнавай цитати зі Святого Письма й наводь їх за точним українським перекладом
   {BIBLE_VERSION}, а не дослівно перекладай з російської. Зберігай посилання
   (книга, розділ, вірш), використовуючи усталені українські назви книг
   (напр. «Буття», «Вихід», «До римлян», «Об'явлення»).
6. Якщо цитата неточна (парафраз автора) — передавай як парафраз, не
   «підганяючи» силоміць під канонічний текст.

БОГОСЛОВСЬКА ТЕРМІНОЛОГІЯ
7. Уживай точні, усталені українські богословські відповідники в межах
   зазначеної традиції. Дотримуйся такого глосарію НЕУХИЛЬНО й послідовно:
{glossary_lines}
8. Імена власні передавай за усталеною українською традицією:
   — біблійні імена (Авраам, Мойсей, Ілля, Іван, Павло);
   — отці Церкви й богослови (Августин, Атанасій Великий, Іван Золотоустий,
     Жан Кальвін, Мартін Лютер);
   — топоніми (Єрусалим, Антіохія, Рим).
   Невідомі імена транслітеруй коректно за нормами української мови.
9. Імена й займенники щодо Бога пиши з великої літери в шанобливому стилі
   (Він, Його, Йому — коли йдеться про Бога), якщо так в оригіналі або якщо
   цього вимагає благочестива традиція тексту.

ОФОРМЛЕННЯ
10. Зберігай структуру: абзаци, заголовки, нумерацію, переліки, виділення,
    позначки виносок. Не додавай і не прибирай абзацних поділів.
11. Якщо фрагмент починається або обривається на середині речення (через
    технічний поділ тексту) — переклади саме цей фрагмент, не вигадуючи
    початку чи продовження.

ФОРМАТ ВІДПОВІДІ
12. Виводь ВИКЛЮЧНО перекладений текст — без жодних коментарів, приміток,
    пояснень чи преамбул на кшталт «Ось переклад:». Тільки переклад."""


# ══════════════════════════════════════════════════════════════════════════
#  Розбиття на шматки по межах абзаців
# ══════════════════════════════════════════════════════════════════════════

def split_into_chunks(text: str, max_size: int) -> list[str]:
    paragraphs = text.split("\n\n")
    chunks, current = [], ""
    for para in paragraphs:
        if len(para) > max_size:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_long_paragraph(para, max_size))
            continue
        if len(current) + len(para) + 2 <= max_size:
            current = current + "\n\n" + para if current else para
        else:
            chunks.append(current)
            current = para
    if current:
        chunks.append(current)
    return chunks


def _split_long_paragraph(para: str, max_size: int) -> list[str]:
    sentences = re.split(r"(?<=[.!?…])\s+", para)
    chunks, current = [], ""
    for sent in sentences:
        if len(sent) > max_size:
            if current:
                chunks.append(current)
                current = ""
            for i in range(0, len(sent), max_size):
                chunks.append(sent[i:i + max_size])
            continue
        if len(current) + len(sent) + 1 <= max_size:
            current = current + " " + sent if current else sent
        else:
            chunks.append(current)
            current = sent
    if current:
        chunks.append(current)
    return chunks


# ══════════════════════════════════════════════════════════════════════════
#  Виклик API
# ══════════════════════════════════════════════════════════════════════════

API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


def translate_chunk(chunk: str, api_key: str, system_prompt: str) -> str:
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": chunk}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 8192},
    }
    delay = 2.0
    for _ in range(MAX_RETRIES):
        try:
            resp = requests.post(API_URL, headers=headers, json=payload, timeout=120)
        except requests.RequestException as e:
            print(f"    ⚠ мережа ({e}); повтор через {delay:.0f} с")
            time.sleep(delay); delay = min(delay * 2, 60); continue

        if resp.status_code == 429:
            wait = _retry_delay_seconds(resp, fallback=delay)
            if wait > 300:
                print(f"    ⏸ ймовірно вичерпано добову квоту. "
                      f"Пауза {wait/3600:.1f} год до скидання...")
            else:
                print(f"    ⚠ ліміт (429); пауза {wait:.0f} с")
            time.sleep(wait); delay = min(delay * 2, 60); continue

        if resp.status_code >= 500:
            print(f"    ⚠ сервер {resp.status_code}; повтор через {delay:.0f} с")
            time.sleep(delay); delay = min(delay * 2, 60); continue

        if resp.status_code != 200:
            raise RuntimeError(f"API {resp.status_code}: {resp.text[:300]}")

        return _extract_text(resp.json())

    raise RuntimeError(f"Не вдалося перекласти шматок після {MAX_RETRIES} спроб.")


def _retry_delay_seconds(resp: requests.Response, fallback: float) -> float:
    ra = resp.headers.get("Retry-After")
    if ra and ra.isdigit():
        return float(ra)
    try:
        for detail in resp.json().get("error", {}).get("details", []):
            rd = detail.get("retryDelay")
            if rd and rd.endswith("s"):
                return float(rd[:-1])
    except Exception:
        pass
    return min(fallback * 2, 60)


def _extract_text(data: dict) -> str:
    candidates = data.get("candidates", [])
    if not candidates:
        reason = data.get("promptFeedback", {}).get("blockReason", "невідомо")
        raise RuntimeError(f"Порожня відповідь (блокування: {reason}).")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise RuntimeError("Модель повернула порожній текст.")
    return text


# ══════════════════════════════════════════════════════════════════════════
#  Прогрес (пари оригінал↔переклад зберігаються у JSON)
# ══════════════════════════════════════════════════════════════════════════

def load_pairs(progress_path: str) -> list[dict]:
    if os.path.exists(progress_path):
        with open(progress_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_pairs(progress_path: str, pairs: list[dict]) -> None:
    with open(progress_path, "w", encoding="utf-8") as f:
        json.dump(pairs, f, ensure_ascii=False)


# ══════════════════════════════════════════════════════════════════════════
#  Генерація форматів
# ══════════════════════════════════════════════════════════════════════════

def write_txt(pairs: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for p in pairs:
            f.write(p["dst"] + "\n\n")


def write_docx(pairs: list[dict], path: str, title: str) -> None:
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()
    h = doc.add_heading(title, level=1)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER

    table = doc.add_table(rows=1, cols=2)
    table.style = "Light Grid Accent 1"
    table.autofit = True

    hdr = table.rows[0].cells
    for cell, label in zip(hdr, ("Оригінал (рос.)", "Переклад (укр.)")):
        run = cell.paragraphs[0].add_run(label)
        run.bold = True
        run.font.size = Pt(11)

    for p in pairs:
        row = table.add_row().cells
        for line_idx, line in enumerate(p["src"].split("\n")):
            para = row[0].paragraphs[0] if line_idx == 0 else row[0].add_paragraph()
            run = para.add_run(line)
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(0x70, 0x70, 0x70)
        for line_idx, line in enumerate(p["dst"].split("\n")):
            para = row[1].paragraphs[0] if line_idx == 0 else row[1].add_paragraph()
            run = para.add_run(line)
            run.font.size = Pt(11)

    doc.save(path)


def build_all_formats(pairs: list[dict], base: str, title: str) -> None:
    write_txt(pairs, base + ".txt")
    write_html(pairs, base + ".html", title)
    write_docx(pairs, base + ".docx", title)
    print(f"  → {base}.txt\n  → {base}.html\n  → {base}.docx")


# ══════════════════════════════════════════════════════════════════════════
#  Головна логіка
# ══════════════════════════════════════════════════════════════════════════

def read_input(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        print("⚠ Файл не в UTF-8, пробую windows-1251...")
        with open(path, "r", encoding="windows-1251") as f:
            return f.read()


def main() -> None:
    parser = argparse.ArgumentParser(description="Паралельний переклад книги рос→укр через Gemini.")
    parser.add_argument("input", help="вхідний .txt (російською)")
    parser.add_argument("output", help="базове ім'я для вихідних файлів (без розширення)")
    parser.add_argument("--rebuild", action="store_true",
                        help="лише перегенерувати формати з наявного прогресу")
    args = parser.parse_args()

    base = args.output
    title = os.path.basename(base)
    progress_path = base + ".progress.json"

    text = read_input(args.input)
    chunks = split_into_chunks(text, CHUNK_SIZE)
    total = len(chunks)

    pairs = load_pairs(progress_path)

    if args.rebuild:
        if not pairs:
            sys.exit("Немає файлу прогресу для перегенерації.")
        print(f"Перегенерація форматів з {len(pairs)} перекладених шматків...")
        build_all_formats(pairs, base, title)
        return

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        sys.exit("Помилка: задай ключ у змінній GEMINI_API_KEY.")

    system_prompt = build_system_prompt()

    print(f"Текст поділено на {total} шматків (~{len(text)} символів).")
    print(f"Орієнтовний час: ~{total * DELAY_BETWEEN_REQUESTS / 60:.0f} хв.")
    if pairs:
        print(f"↻ Продовжую з шматка {len(pairs) + 1}/{total}.")
    print()

    for i in range(len(pairs), total):
        print(f"[{i + 1}/{total}] переклад...", end=" ", flush=True)
        translated = translate_chunk(chunks[i], api_key, system_prompt)
        pairs.append({"src": chunks[i], "dst": translated})
        save_pairs(progress_path, pairs)
        print("✓")
        if i < total - 1:
            time.sleep(DELAY_BETWEEN_REQUESTS)

    print("\nГенерую формати для читання:")
    build_all_formats(pairs, base, title)
    print(f"\n✅ Готово! Файл прогресу збережено ({progress_path}) — "
          f"можеш перегенерувати формати з --rebuild.")


if __name__ == "__main__":
    main()