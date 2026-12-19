"""
КАЛЕНДАРЬ В СТИЛЕ ColorOS 17 (стекло, градиенты, плавные анимации) — ПК и Android.

ЗАПУСК НА ПК
  1. Установите Python 3.11+ (python.org)
  2. pip install -U flet flet-android-notifications
  3. python main.py

APK ДЛЯ ANDROID — ОДНОЙ КОМАНДОЙ
  python main.py build
  Скрипт сам создаст папку сборки, запустит flet build apk и положит готовый
  ColorOS_Calendar.apk рядом с main.py. Первый раз 10–30 минут, нужен интернет
  и ~6 ГБ места, а также Git (git-scm.com/download/win; подойдёт и Git из
  Visual Studio — скрипт найдёт его сам; после установки перезапустите
  PyCharm/терминал). На Windows включите «Режим разработчика» (Параметры → Для
  разработчиков). Потом перекиньте APK на телефон и установите.
  Ошибка «Connection closed» / storage.googleapis.com — нет доступа к серверам
  Google: включите VPN на весь ПК (не только в браузере) и запустите снова.
  Предупреждение про Visual Studio игнорируйте — для APK он не нужен.
  Полный лог сборки сохраняется в build_log.txt рядом с main.py.
  Быстрый тест на телефоне без сборки: flet run --android main.py
  (приложение Flet на телефоне, ПК и телефон в одной Wi-Fi сети).

ИНТЕРФЕЙС
  - ☰ — выдвижная панель, «+» справа внизу — новое событие.
  - Свайп или стрелки — месяц. Снизу полоска расписания дня: нажмите на пустой
    участок — новое событие, на заголовок со стрелкой — свернуть/развернуть список.
  - Настройки (в выдвижной панели) — отдельный экран: тема, акцент, фото фона,
    начало недели, напоминание, длительность события, границы полоски дня.
  - Уведомления и «календарь по умолчанию» работают только в APK.
  - Данные хранятся в coloros_glass.json.
"""
import calendar
import glob
import json
import math
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta

import flet as ft

try:
    from flet_android_notifications import FletAndroidNotifications
except ImportError:
    FletAndroidNotifications = None

REM = [(-1, "Нет"), (0, "Вовремя"), (10, "10 мин"), (30, "30 мин"), (60, "1 час"), (1440, "1 день")]
DUR = [(30, "30 мин"), (60, "1 час"), (90, "1,5 часа"), (120, "2 часа"), (180, "3 часа")]
WEEK = [(0, "Понедельник"), (6, "Воскресенье")]
FILL = dict(left=0, top=0, right=0, bottom=0)
# чтобы Android предлагал это приложение как календарь
CAL = """<intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.APP_CALENDAR"/><category android:name="android.intent.category.DEFAULT"/></intent-filter>
<intent-filter><action android:name="android.intent.action.VIEW"/><category android:name="android.intent.category.DEFAULT"/><data android:scheme="content" android:host="com.android.calendar"/></intent-filter>
<intent-filter><action android:name="android.intent.action.VIEW"/><action android:name="android.intent.action.EDIT"/><action android:name="android.intent.action.INSERT"/><category android:name="android.intent.category.DEFAULT"/><data android:mimeType="time/epoch"/><data android:mimeType="vnd.android.cursor.item/event"/><data android:mimeType="vnd.android.cursor.dir/event"/></intent-filter>
"""

# (название, 4 цвета градиента, акцент)
THEMES = [
    ("Чёрная", ["#000000"] * 4, "#4C8DFF"),
    ("ColorOS 17", ["#0A1060", "#2F2FD8", "#8B4DF5", "#FF7A1A"], "#FFB23E"),
    ("Рассвет", ["#1A1060", "#6A3DE8", "#E0558F", "#FF9A3C"], "#FFC857"),
    ("Аврора", ["#021B2B", "#0B6E6E", "#2DBE8E", "#7B5CF5"], "#7CFFCB"),
    ("Океан", ["#031B34", "#0B4F8A", "#1596C9", "#2DD4D0"], "#4FD1FF"),
    ("Лаванда", ["#1B1240", "#4B3A9E", "#9B7BE8", "#E3A8F0"], "#E7C6FF"),
    ("Сакура", ["#2A0E24", "#7A2A5E", "#D9588F", "#FFA3A3"], "#FFB3C7"),
    ("Лес", ["#06201A", "#0E4D3C", "#1E8A62", "#7ED957"], "#5BE3A0"),
    ("Закат", ["#2A0E1A", "#7A2538", "#D9503A", "#FFB04A"], "#FFB86B"),
    ("Лава", ["#1A0508", "#6B0F1A", "#D12F1F", "#FF8A1F"], "#FFC24A"),
    ("Мята", ["#052024", "#0F5560", "#3FB8A8", "#B7F0D0"], "#9DF5D0"),
    ("Полночь", ["#05050F", "#0E1038", "#1B1F6B", "#3A2A8F"], "#8FA0FF"),
    ("Графит", ["#0B0D12", "#161B26", "#222B3D", "#10131A"], "#2AD181"),
    ("Неон", ["#12002F", "#7A00FF", "#FF00C8", "#00E5FF"], "#00F0FF"),
    ("Радуга", ["#5B1A8E", "#1E5BD8", "#12A67A", "#D9A400", "#E0522F", "#C2247A"], "#FFFFFF"),
    ("Персик", ["#4A1D3D", "#B8476A", "#F28A72", "#FFC89A"], "#FFE0B8"),
    ("Изумруд", ["#00140F", "#005F46", "#00A878", "#0077B6"], "#70FFC9"),
    ("Космос", ["#02010F", "#1B0B4B", "#5A189A", "#0A4C8C"], "#C9A7FF"),
    ("Арбуз", ["#062E22", "#1F8A55", "#E8476B", "#FF8A80"], "#FFD1D9"),
    ("Сумерки", ["#0F2027", "#2C5364", "#8E54A0", "#F2709C", "#FF9472"], "#FFC3A0"),
]
TXT, DIM, OFF, DARK, CLEAR = "#FFFFFF", "#8CFFFFFF", "#40FFFFFF", "#000000", "#00FFFFFF"
ACCENTS = ["#FFFFFF", "#4C8DFF", "#2AD181", "#FFB23E", "#FF5D5D", "#BF5AF2", "#FF8FB1", "#4FD1FF"]
MONTHS = "Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь".split()
GEN = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
WD = "Пн Вт Ср Чт Пт Сб Вс".split()
WDF = "Понедельник Вторник Среда Четверг Пятница Суббота Воскресенье".split()
DIR = os.getenv("FLET_APP_STORAGE_DATA") or os.path.expanduser("~")
FILE = os.path.join(DIR, "coloros_glass.json")
C = ft.Alignment(0, 0)
COVER = (getattr(ft, "BoxFit", None) or ft.ImageFit).COVER


def hatch():  # диагональная штриховка «свободного времени» как на полоске-образце
    try:
        return ft.LinearGradient(
            begin=ft.Alignment(0, -1), end=ft.Alignment(0, 0),
            colors=["#24FFFFFF", "#24FFFFFF", "#0DFFFFFF", "#0DFFFFFF"], stops=[0, 0.5, 0.5, 1],
            tile_mode=ft.GradientTileMode.REPEATED, rotation=-math.pi / 4)
    except Exception:  # старая версия Flet — будет просто серая полоска
        return None


HATCH = hatch()


def rel(d):  # «Вчера», «Сегодня», «Завтра» или день недели
    return {0: "Сегодня", -1: "Вчера", 1: "Завтра"}.get((d - date.today()).days, WDF[d.weekday()])


def anim(ms=300, curve=ft.AnimationCurve.EASE_OUT):
    return ft.Animation(ms, curve)


def pad(l, t, r, b):
    return ft.Padding(left=l, top=t, right=r, bottom=b)


def border(w, c):
    s = ft.BorderSide(w, c)
    return ft.Border(s, s, s, s)


KEYS = ("ev", "th", "a", "photo", "rem", "dur", "fd", "h0", "h1")


def load():
    base = {"ev": {}, "th": 0, "a": "", "photo": "", "rem": 10,
            "dur": 60, "fd": 0, "h0": 9, "h1": 18}
    try:
        with open(FILE, encoding="utf-8") as f:
            return {**base, **json.load(f)}
    except Exception:
        return base


def save(st):
    try:
        with open(FILE, "w", encoding="utf-8") as f:
            json.dump({k: st[k] for k in KEYS}, f, ensure_ascii=False)
    except Exception:
        pass


def norm(s):  # "9.5" -> "09:05"; "" — весь день; None — ошибка
    s = s.strip().replace(".", ":")
    if not s:
        return ""
    try:
        h, _, m = s.partition(":")
        h, m = int(h), int(m or 0)
    except ValueError:
        return None
    return f"{h:02}:{m:02}" if 0 <= h < 24 and 0 <= m < 60 else None


def find_git():  # обычный Git или Git, встроенный в Visual Studio
    g = shutil.which("git")
    if g:
        return g
    pf = [os.environ.get("ProgramFiles", r"C:\Program Files"),
          os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")]
    pats = [os.path.join(p, r"Git\cmd\git.exe") for p in pf]
    pats.append(os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Programs\Git\cmd\git.exe"))
    pats += [os.path.join(p, r"Microsoft Visual Studio\*\*\Common7\IDE\CommonExtensions\Microsoft"
                             r"\TeamFoundation\Team Explorer\Git\cmd\git.exe") for p in pf]
    for pat in pats:
        hits = glob.glob(pat)
        if hits:
            return hits[0]


def build_apk():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    work = os.path.join(here, "coloros_calendar_build")
    os.makedirs(work, exist_ok=True)
    shutil.copyfile(os.path.abspath(__file__), os.path.join(work, "main.py"))
    with open(os.path.join(work, "pyproject.toml"), "w", encoding="utf-8") as f:
        f.write('[project]\nname = "coloros_calendar_build"\nversion = "1.1.0"\n'
                'dependencies = ["flet", "flet-android-notifications"]\n\n'
                '[tool.flet.android.permission]\n'
                '"android.permission.POST_NOTIFICATIONS" = true\n'
                '"android.permission.RECEIVE_BOOT_COMPLETED" = true\n')
    patcher = shutil.which("flet-android-notifications-patch")
    if not patcher:
        sys.exit("Выполните: pip install -U flet flet-android-notifications")
    exe = shutil.which("flet")
    if not exe:
        sys.exit("Сначала выполните: pip install -U flet (и откройте новый терминал)")
    git = find_git()
    if not git:
        sys.exit("Git не найден ни в системе, ни в Visual Studio (он нужен Flutter). Установите: "
                 "https://git-scm.com/download/win (всё по умолчанию), затем ПОЛНОСТЬЮ закройте "
                 "и снова откройте PyCharm/терминал.")
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    env["PATH"] = os.path.dirname(git) + os.pathsep + env.get("PATH", "")
    home = os.path.expanduser("~")
    if os.name == "nt" and (not home.isascii() or " " in home):
        base = "C:\\flet_build"  # Flutter/Gradle ломаются на путях с кириллицей и пробелами
        os.makedirs(base, exist_ok=True)
        env.update(USERPROFILE=base, HOME=base, PUB_CACHE=base + "\\pub", GRADLE_USER_HOME=base + "\\gradle")
        print("! В пути пользователя есть кириллица/пробел: собираю в", base)
    try:  # серверы Google (в РФ часто недоступны)
        urllib.request.urlopen("https://storage.googleapis.com", timeout=8)
    except urllib.error.HTTPError:
        pass  # сервер ответил — доступ есть
    except Exception:
        print("! storage.googleapis.com недоступен: включаю зеркала Flutter.\n"
              "! Для Gradle и Android SDK всё равно лучше включить VPN на весь ПК.")
        env["PUB_HOSTED_URL"] = "https://pub.flutter-io.cn"
        env["FLUTTER_STORAGE_BASE_URL"] = "https://storage.flutter-io.cn"
    print("Сборка APK: первый раз 10-30 минут, нужен интернет и ~6 ГБ места...")
    log = os.path.join(here, "build_log.txt")
    fdir = os.path.join(work, "build", "flutter")
    fail = "\nСборка не удалась. Проверьте сеть/VPN. Полный лог: " + log
    with open(log, "w", encoding="utf-8") as lf:
        def run(cmd, cwd):
            p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            p.stdin.write("y\n" * 20)
            p.stdin.close()
            for line in p.stdout:
                print(line, end="")
                lf.write(line)
            return p.wait()

        run([exe, "build", "apk"], work)  # может упасть до патча — это нормально
        if not os.path.isdir(fdir) or run([patcher, "--project-root", fdir], work):
            sys.exit(fail)
        mf = os.path.join(fdir, "android", "app", "src", "main", "AndroidManifest.xml")
        with open(mf, encoding="utf-8") as f:
            xml = f.read()
        if "APP_CALENDAR" not in xml:
            with open(mf, "w", encoding="utf-8") as f:
                f.write(xml.replace("</activity>", CAL + "</activity>", 1))
        uhome = env.get("USERPROFILE" if os.name == "nt" else "HOME", "")
        found = sorted(glob.glob(os.path.join(uhome, "flutter", "*", "bin",
                                              "flutter.bat" if os.name == "nt" else "flutter")))
        flutter = found[-1] if found else shutil.which("flutter")
        env["SERIOUS_PYTHON_SITE_PACKAGES"] = os.path.join(work, "build", "site-packages")
        if not flutter or run([flutter, "build", "apk", "--release"], fdir):
            sys.exit(fail)
    apk = os.path.join(fdir, "build", "app", "outputs", "flutter-apk", "app-release.apk")
    out = os.path.join(here, "ColorOS_Calendar.apk")
    shutil.copyfile(apk, out)
    print("Готово:", out)


def main(page: ft.Page):
    page.title = "Календарь"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#000000"
    page.padding = 0
    try:
        page.window.width, page.window.height = 400, 820
    except Exception:
        pass

    today = date.today()
    st = {**load(), "y": today.year, "m": today.month, "sel": today, "open": True}
    cells = {}
    acc = lambda: st["a"] or THEMES[st["th"]][2]
    title = ft.Text(size=26, weight=ft.FontWeight.W_300, color=TXT)
    sub = ft.Text(size=13, color=DIM)
    wdays = ft.Row(spacing=0)
    grid = ft.Column(spacing=0, tight=True)
    agenda = ft.Column(expand=True, spacing=0, scroll=ft.ScrollMode.AUTO)
    gridbox = ft.Container(grid, animate_opacity=anim(180))
    agbox = ft.Container(agenda, expand=True, animate_opacity=anim(150))
    bg = ft.Container(animate=anim(500), **FILL)
    photo = ft.Container(visible=False, **FILL)
    android = page.platform == ft.PagePlatform.ANDROID
    notif = None
    if FletAndroidNotifications and android:
        notif = FletAndroidNotifications()
        if hasattr(page, "services"):
            page.services.append(notif)
        else:
            page.overlay.append(notif)


    async def sync():  # перепланировать все напоминания
        if not notif:
            return
        try:
            if not await notif.request_permissions():
                return
            await notif.cancel_all()
            plan = []
            for k, day in st["ev"].items():
                for x in day:
                    r = x.get("r", st["rem"])
                    t = datetime.fromisoformat(f"{k}T{x['time'] or '09:00'}") - timedelta(minutes=r)
                    if r >= 0 and t > datetime.now():
                        plan.append((t, x))
            for i, (t, x) in enumerate(sorted(plan, key=lambda p: p[0])[:100], 1):
                await notif.schedule_notification(notification_id=i, title=x["t"],
                                                  body=x["time"] or "Весь день", scheduled_time=t)
        except Exception as ex:
            print("Уведомления:", ex)

    def chips(cur, choose, opts=REM):
        return [ft.Container(ft.Text(n, size=12, color=DARK if v == cur else TXT), border_radius=14,
                             bgcolor=acc() if v == cur else "#1FFFFFFF", padding=pad(10, 6, 10, 6),
                             on_click=lambda e, v=v: choose(v)) for v, n in opts]

    def show(dlg):
        page.show_dialog(dlg) if hasattr(page, "show_dialog") else page.open(dlg)

    def hide(dlg):
        page.pop_dialog() if hasattr(page, "pop_dialog") else page.close(dlg)

    def swap(box, fn):
        box.opacity = 0
        page.update()
        time.sleep(0.1)
        fn()
        box.opacity = 1
        page.update()

    # ---------- календарь ----------
    def style(d):
        circle, txt, dot = cells[d]
        cur, is_t, is_s = d.month == st["m"], d == today, d == st["sel"]
        txt.color = DARK if is_t else acc() if is_s else TXT if cur and d.weekday() < 5 else DIM if cur else OFF
        circle.bgcolor = acc() if is_t else CLEAR
        circle.border = border(1, acc() if is_s else CLEAR)
        dot.bgcolor = acc() if st["ev"].get(d.isoformat()) else CLEAR

    def cell(d):
        txt = ft.Text(str(d.day), size=14)
        circle = ft.Container(txt, width=32, height=32, border_radius=16, alignment=C, animate=anim(200))
        dot = ft.Container(width=4, height=4, border_radius=2)
        cells[d] = (circle, txt, dot)
        style(d)
        return ft.Container(
            ft.Column([circle, dot], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            expand=True, height=42, alignment=C, on_click=lambda e: pick(d))

    def fill_month():
        title.value, sub.value = MONTHS[st["m"] - 1], str(st["y"])
        fd = st["fd"]
        wdays.controls = [ft.Container(ft.Text(w, size=11, color=DIM), expand=True, alignment=C)
                          for w in WD[fd:] + WD[:fd]]
        cells.clear()
        grid.controls = [ft.Row([cell(d) for d in w], spacing=0)
                         for w in calendar.Calendar(fd).monthdatescalendar(st["y"], st["m"])]

    # ---------- полоска расписания дня ----------
    def span(x):  # (начало, конец) в минутах; None — событие на весь день
        t = norm(x["time"])
        if not t:
            return None
        a = int(t[:2]) * 60 + int(t[3:])
        return a, min(a + (x.get("d") or st["dur"]), 1440)

    def hm(m):
        return f"{m // 60 % 24:02}:{m % 60:02}"

    def item(i, x):
        s = span(x)
        return ft.Container(ft.Row([
            ft.Container(width=3, height=30, border_radius=2, bgcolor=x["c"]),
            ft.Column([ft.Text(x["t"], color=TXT, size=14),
                       ft.Text(f"{hm(s[0])} – {hm(s[1])}" if s else "Весь день", color=DIM, size=11)],
                      spacing=0, expand=True),
            ft.IconButton(icon=ft.Icons.CLOSE, icon_color=DIM, icon_size=16, on_click=lambda e: remove(i)),
        ]), bgcolor="#14FFFFFF", border_radius=12, padding=pad(10, 2, 0, 2))

    def strip(d):
        items = sorted(((s[0], s[1], x) for x in st["ev"].get(d.isoformat(), []) if (s := span(x))),
                       key=lambda t: t[0])
        h0 = min([st["h0"]] + [a // 60 for a, _, _ in items])  # границы расширяются под события
        h1 = max([st["h1"]] + [-(-b // 60) for _, b, _ in items])
        if h1 - h0 > 12 and (h1 - h0) % 2:
            h0, h1 = (h0, h1 + 1) if h1 < 24 else (h0 - 1, h1)
        step = 1 if h1 - h0 <= 12 else 2

        segs, pos = [], h0 * 60  # события и промежутки между ними
        for a, b, x in items:
            a = max(a, pos)  # перекрывающиеся события обрезаем
            if b > a:
                if a > pos:
                    segs.append((pos, a, None))
                segs.append((a, b, x))
                pos = b
        if pos < h1 * 60:
            segs.append((pos, h1 * 60, None))

        def seg(a, b, x):
            if x:
                bar = ft.Container(height=8, border_radius=4, bgcolor=x["c"], tooltip=x["t"])
                click = None
            else:
                bar = ft.Container(height=8, border_radius=4,
                                   **({"gradient": HATCH} if HATCH else {"bgcolor": "#1FFFFFFF"}))
                click = lambda e: add_event(a // 60, a % 60)
            return ft.Container(bar, expand=b - a, padding=pad(1.5, 8, 1.5, 8), on_click=click)

        labels = []
        for h in range(h0, h1 + 1, step):
            if labels:  # маленькая засечка между подписями
                labels.append(ft.Container(ft.Container(width=1, height=4, bgcolor="#59FFFFFF"),
                                           padding=pad(0, 3, 0, 0)))
            labels.append(ft.Text(str(h), size=13, color=DIM))
        return ft.Column([
            ft.Row([seg(*sg) for sg in segs], spacing=0),
            ft.Row(labels, alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                   vertical_alignment=ft.CrossAxisAlignment.START),
        ], spacing=0)

    def toggle(e):
        st["open"] = not st["open"]
        fill_agenda()
        page.update()

    def fill_agenda():
        d = st["sel"]
        evs = st["ev"].get(d.isoformat(), [])
        tail = "Расписание на сегодня" if d == date.today() else "Расписание на день"
        head = ft.Container(ft.Row([
            ft.Text(rel(d), size=15, color=DIM),
            ft.Text(f"{d.day} {GEN[d.month - 1]}", size=15, color=DIM),
            ft.Text(tail, size=15, color=DIM, expand=True, no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS),
            ft.Icon(ft.Icons.KEYBOARD_ARROW_UP if st["open"] else ft.Icons.KEYBOARD_ARROW_DOWN,
                    color=DIM, size=24),
        ], spacing=12), on_click=toggle)
        card = ft.Container(ft.Column([head, strip(d)], spacing=6), bgcolor="#1AFFFFFF", border_radius=20,
                            border=border(1, "#14FFFFFF"), padding=pad(16, 14, 16, 8))
        if not st["open"]:
            rows = []
        elif evs:
            rows = [item(i, x) for i, x in enumerate(evs)]
        else:
            rows = [ft.Text("Событий нет — нажмите на полоску или «+»", size=13, color=DIM)]
        agenda.controls = [card, ft.Container(ft.Column(rows, spacing=6), padding=pad(0, 10, 0, 0)),
                           ft.Container(height=80)]  # место под «+»

    def render():
        fill_month()
        fill_agenda()
        page.update()

    def shift(n):
        m = st["m"] + n
        st["y"] += (m - 1) // 12
        st["m"] = (m - 1) % 12 + 1
        swap(gridbox, fill_month)

    def pick(d):
        old, st["sel"] = st["sel"], d
        if (d.year, d.month) == (st["y"], st["m"]):
            if old in cells:
                style(old)
            style(d)
        else:
            st["y"], st["m"] = d.year, d.month
            swap(gridbox, fill_month)
        swap(agbox, fill_agenda)

    def swipe(e):
        v = getattr(e, "primary_velocity", 0) or 0
        if abs(v) > 300:
            shift(1 if v < 0 else -1)

    def changed():
        save(st)
        page.run_task(sync)
        if st["sel"] in cells:
            style(st["sel"])
        swap(agbox, fill_agenda)

    def remove(i):
        k = st["sel"].isoformat()
        st["ev"][k].pop(i)
        if not st["ev"][k]:
            del st["ev"][k]
        changed()

    def dialog(ttl, body, actions):
        shape = ft.RoundedRectangleBorder(radius=20, side=ft.BorderSide(1, "#33FFFFFF"))
        return ft.AlertDialog(bgcolor="#000000", shape=shape, title=ft.Text(ttl, size=20),
                              content=ft.Column(body, width=280, tight=True, spacing=14, scroll=ft.ScrollMode.AUTO),
                              actions=actions)

    def dot_button(color, on, click, size=34, **kw):
        return ft.Container(width=size, height=size, border_radius=size / 2, bgcolor=color,
                            border=border(3 if on else 1, "#FFFFFF" if on else "#40FFFFFF"),
                            on_click=click, **kw)

    def add_event(h=None, mi=0):
        now = datetime.now()
        ch = {"c": acc(), "r": st["rem"], "d": st["dur"], "h": now.hour if h is None else h,
              "m": now.minute if h is None else mi}
        name = ft.TextField(label="Название", border_radius=12, border_color="#33FFFFFF",
                            focused_border_color=acc())
        allday = ft.Checkbox(label="Весь день")

        def wheel(key, n):
            return ft.Container(ft.CupertinoPicker(
                controls=[ft.Text(f"{i:02}", size=20, color=TXT) for i in range(n)],
                selected_index=ch[key], item_extent=34, looping=True,
                on_change=lambda e: ch.update({key: int(e.data)})), width=90, height=120)

        wheels = ft.Row([wheel("h", 24), ft.Text(":", size=22), wheel("m", 60)],
                        alignment=ft.MainAxisAlignment.CENTER)
        pal = ft.Row(spacing=10, run_spacing=10, wrap=True)
        rem = ft.Row(spacing=6, run_spacing=6, wrap=True)
        dur = ft.Row(spacing=6, run_spacing=6, wrap=True)

        def paint():
            dur.controls = chips(ch["d"], lambda v: (ch.update(d=v), paint()), DUR)
            pal.controls = [dot_button(c, c == ch["c"], lambda e, c=c: (ch.update(c=c), paint()), 26)
                            for c in ACCENTS]
            rem.controls = chips(ch["r"], lambda v: (ch.update(r=v), paint()))
            page.update()

        def ok(e):
            t = (name.value or "").strip()
            if not t:
                name.error_text = "Введите название"
                page.update()
                return
            day = st["ev"].setdefault(st["sel"].isoformat(), [])
            day.append({"t": t, "time": "" if allday.value else f"{ch['h']:02}:{ch['m']:02}",
                        "c": ch["c"], "r": ch["r"], "d": ch["d"]})
            day.sort(key=lambda x: x["time"])
            hide(dlg)
            changed()

        b = ft.ButtonStyle(color=acc())
        dlg = dialog("Новое событие", [name, wheels, allday, ft.Text("Длительность", color=DIM), dur,
                      ft.Text("Напомнить за", color=DIM), rem, pal],
                     [ft.TextButton("Отмена", style=b, on_click=lambda e: hide(dlg)),
                      ft.TextButton("Сохранить", style=b, on_click=ok)])
        paint()
        show(dlg)

    # ---------- фон и настройки ----------
    def apply():
        cols = THEMES[st["th"]][1]
        has = bool(st["photo"]) and os.path.exists(st["photo"])
        photo.visible = has
        if has:
            photo.content = ft.Stack([ft.Image(src=st["photo"], fit=COVER, **FILL),
                                      ft.Container(bgcolor="#99000000", **FILL)])
        bg.gradient = ft.LinearGradient(begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1), colors=cols)
        plus.bgcolor = acc()
        render()

    def set_photo(p):
        if not p:
            return
        try:
            dst = os.path.join(DIR, f"bg_{int(time.time())}{os.path.splitext(p)[1]}")
            shutil.copyfile(p, dst)
            p = dst
        except Exception:
            pass
        st["photo"] = p
        save(st)
        apply()
        fill_settings()

    async def pick_new():  # Flet 1.x
        fp = ft.FilePicker()
        page.services.append(fp)
        page.update()
        files = await fp.pick_files(file_type=ft.FilePickerFileType.IMAGE)
        if files:
            set_photo(files[0].path)

    def pick_photo(e):
        if hasattr(page, "services"):
            page.run_task(pick_new)
        else:  # Flet 0.2x
            fp = ft.FilePicker(on_result=lambda r: r.files and set_photo(r.files[0].path))
            page.overlay.append(fp)
            page.update()
            fp.pick_files(file_type=ft.FilePickerFileType.IMAGE)

    def pref(look=False, **kw):  # сохранить настройку и перерисовать экран настроек
        st.update(kw)
        save(st)
        if look:
            apply()
        fill_settings()

    def open_settings(on):
        main_wrap.visible, set_wrap.visible = not on, on
        if on:
            fill_settings()
        else:
            render()
        page.update()

    def fill_settings():
        has = bool(st["photo"]) and os.path.exists(st["photo"])
        b = ft.ButtonStyle(color=acc())

        def sec(name, *rows):
            return ft.Column([
                ft.Text(name, size=13, weight=ft.FontWeight.W_500, color=acc()),
                ft.Container(ft.Column(list(rows), spacing=18), bgcolor="#14FFFFFF", border_radius=18,
                             border=border(1, "#1FFFFFFF"), padding=pad(16, 16, 16, 16))], spacing=8)

        def opt(label, body, hint=None):
            return ft.Column([ft.Text(label, size=15, color=TXT)]
                             + ([ft.Text(hint, size=12, color=DIM)] if hint else []) + [body], spacing=6)

        def line(label, body):
            return ft.Row([ft.Text(label, size=15, color=TXT, expand=True), body],
                          vertical_alignment=ft.CrossAxisAlignment.CENTER)

        def tile(i, name, cols):
            on = i == st["th"] and not has
            return ft.Container(ft.Column([
                ft.Container(ft.Icon(ft.Icons.CHECK, color=TXT, size=20) if on else None, width=68, height=44,
                             border_radius=12, alignment=C, border=border(2 if on else 1, TXT if on else "#33FFFFFF"),
                             gradient=ft.LinearGradient(begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1),
                                                        colors=cols)),
                ft.Text(name, size=11, color=TXT if on else DIM, text_align=ft.TextAlign.CENTER),
            ], spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                width=72, on_click=lambda e: pref(True, th=i, a="", photo=""))

        def stepper(key):
            def bump(n):
                v = st[key] + n
                lo, hi = (0, st["h1"] - 2) if key == "h0" else (st["h0"] + 2, 24)
                if lo <= v <= hi:
                    pref(**{key: v})
            return ft.Row([
                ft.IconButton(icon=ft.Icons.REMOVE, icon_color=DIM, icon_size=20, on_click=lambda e: bump(-1)),
                ft.Text(f"{st[key]:02}:00", size=16, color=TXT, width=56, text_align=ft.TextAlign.CENTER),
                ft.IconButton(icon=ft.Icons.ADD, icon_color=DIM, icon_size=20, on_click=lambda e: bump(1)),
            ], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER)

        def set_rem(v):
            pref(rem=v)
            page.run_task(sync)

        themes = ft.Row([tile(i, n, c) for i, (n, c, _) in enumerate(THEMES)],
                        wrap=True, spacing=8, run_spacing=12)
        colors = ft.Row([dot_button(c, c == acc(), lambda e, c=c: pref(True, a=c)) for c in ACCENTS],
                        wrap=True, spacing=10, run_spacing=10)
        photo_row = ft.Row([ft.TextButton("Выбрать", icon=ft.Icons.IMAGE, style=b, on_click=pick_photo),
                            ft.TextButton("Убрать", style=b, on_click=lambda e: pref(True, photo=""))],
                           wrap=True)
        set_col.controls = [
            sec("Оформление",
                opt("Тема", themes), opt("Цвет акцента", colors),
                opt("Своё фото на фон", photo_row, "Выбрано" if has else "Не выбрано")),
            sec("Календарь",
                opt("Неделя начинается с", chips(st["fd"], lambda v: pref(fd=v), WEEK)),
                opt("Напоминание по умолчанию", chips(st["rem"], set_rem)),
                opt("Длительность события", chips(st["dur"], lambda v: pref(dur=v), DUR),
                    "Для новых событий — длина отрезка на полоске дня")),
            sec("Полоска дня",
                line("Начало", stepper("h0")), line("Конец", stepper("h1")),
                ft.Text("Если событие выходит за эти рамки, полоска расширится сама.", size=12, color=DIM)),
            ft.Container(height=24),
        ]
        page.update()

    # ---------- интерфейс ----------
    def ib(icon, f, tip):
        return ft.IconButton(icon=icon, icon_color=DIM, icon_size=22, tooltip=tip, on_click=f)

    plus = ft.Container(ft.Icon(ft.Icons.ADD, color=DARK, size=28), width=56, height=56,
                        border_radius=28, right=18, bottom=18, alignment=C, on_click=lambda e: add_event())

    def drawer(opened):
        panel.offset = ft.Offset(0 if opened else -1, 0)
        scrim.visible = opened
        page.update()

    def go(fn):
        drawer(False)
        fn()

    b = ft.ButtonStyle(color=TXT)
    panel = ft.Container(ft.Column([
        ft.Text("Календарь", size=22, color=TXT),
        ft.TextButton("Сегодня", icon=ft.Icons.TODAY, style=b, on_click=lambda e: go(lambda: pick(today))),
        ft.TextButton("Настройки", icon=ft.Icons.SETTINGS_OUTLINED, style=b,
                      on_click=lambda e: go(lambda: open_settings(True))),
    ], spacing=14), width=220, left=0, top=0, bottom=0, padding=pad(16, 20, 16, 16), bgcolor="#F2101018",
        offset=ft.Offset(-1, 0), animate_offset=anim(250))
    scrim = ft.Container(bgcolor="#80000000", visible=False, on_click=lambda e: drawer(False), **FILL)
    head = ft.Row([
        ib(ft.Icons.MENU, lambda e: drawer(True), "Меню"),
        ft.Column([title, sub], spacing=0, expand=True),
        ib(ft.Icons.CHEVRON_LEFT, lambda e: shift(-1), "Назад"),
        ib(ft.Icons.CHEVRON_RIGHT, lambda e: shift(1), "Вперёд"),
    ])
    body = ft.Container(ft.Column([
        head, wdays, ft.GestureDetector(content=gridbox, on_horizontal_drag_end=swipe),
        ft.Divider(height=17, color="#1FFFFFFF"), agbox,
    ], spacing=4, expand=True), padding=pad(10, 8, 10, 0), **FILL)

    main_layer = ft.SafeArea(ft.Stack([body, plus, scrim, panel], expand=True), expand=True)
    main_wrap = ft.Container(main_layer, **FILL)

    # экран настроек: лежит поверх фона, поэтому смена темы видна сразу
    set_head = ft.Row([ib(ft.Icons.ARROW_BACK, lambda e: open_settings(False), "Назад"),
                       ft.Text("Настройки", size=26, weight=ft.FontWeight.W_300, color=TXT)])
    set_col = ft.Column(spacing=18, expand=True, scroll=ft.ScrollMode.AUTO)
    set_wrap = ft.Container(ft.SafeArea(ft.Container(ft.Column([set_head, set_col], spacing=10, expand=True),
                                                     padding=pad(14, 8, 14, 0), expand=True), expand=True),
                            visible=False, **FILL)

    page.add(ft.Stack([bg, photo, main_wrap, set_wrap], expand=True))
    apply()
    page.run_task(sync)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        build_apk()
    else:
        (ft.run if hasattr(ft, "run") else ft.app)(main)
