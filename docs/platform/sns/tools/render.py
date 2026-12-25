"""SNS素材の生成（全投稿リール・ストーリーズ画像・固定投稿画像）。

使い方: python3 render.py <出力フォルダ> [--brand "運営名"]
- フォントは Noto Sans CJK（SIL Open Font License。商用利用可）
- 事例はすべて架空。保証・効果の数字は入れない（common.md 5章）
"""
import argparse
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
BG = (15, 27, 45)
BG2 = (24, 40, 64)
WHITE = (245, 247, 250)
MUTED = (160, 174, 192)
ACC = {0: (200, 210, 225), 1: (46, 196, 182), 2: (244, 162, 97), 3: (155, 140, 255), 4: (255, 107, 107)}
SERIES = {0: "AIで道筋をつくる", 1: "①経営のAI化", 2: "②家計・積立", 3: "③目標ロードマップ", 4: "④受験ロードマップ"}
FPS = 30
W, H = 1080, 1920
BRAND = ""
SWIPE = False  # カルーセルとして書き出すときだけ「スワイプ ▶」を出す（今はリールのみ）


def font(size, bold=True):
    return ImageFont.truetype(FONT if bold else FONT_R, size, index=0)


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


NO_HEAD = set("、。，．・：；？！」』）】〕〉》ー～ぁぃぅぇぉっゃゅょァィゥェォッャュョ")
NO_TAIL = set("「『（【〔〈《")


def wrap(draw, text, f, maxw):
    """日本語の禁則（行頭に句読点・閉じかっこ・小書き文字を置かない、行末に開きかっこを置かない）つき折り返し。"""
    lines = []
    for para in text.split("\n"):
        cur = ""
        for ch in para:
            if draw.textlength(cur + ch, font=f) > maxw and cur:
                if ch in NO_HEAD:  # 前の文字ごと次の行へ送る
                    carry = cur[-1]
                    cur = cur[:-1]
                    lines.append(cur)
                    cur = carry + ch
                elif cur[-1] in NO_TAIL:
                    carry = cur[-1]
                    lines.append(cur[:-1])
                    cur = carry + ch
                else:
                    lines.append(cur)
                    cur = ch
            else:
                cur += ch
        if cur and lines and len(cur) <= 3 and len(lines[-1]) > 6:
            # 短すぎる最終行を作らない：前の行の末尾を数文字おろす（禁則を守る位置で）
            prev = lines[-1]
            k = 4 - len(cur)
            while k < len(prev) - 3 and (prev[-k] in NO_HEAD or prev[-k - 1] in NO_TAIL):
                k += 1
            lines[-1], cur = prev[:-k], prev[-k:] + cur
        if cur:
            lines.append(cur)
    return lines


def text_block(img, d, lines, y, size, color=WHITE, t=1.0, stagger=0.25, center=True, x=90, bold=True, gap=1.3):
    """行ごとに下からフェードイン。t は 0〜(行数*stagger+1)。"""
    f = font(size, bold)
    for i, line in enumerate(lines):
        p = ease((t - i * stagger) / 0.6) if t < 99 else 1.0
        if p <= 0:
            y += int(size * gap)
            continue
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        tw = ld.textlength(line, font=f)
        tx = (img.width - tw) / 2 if center else x
        ld.text((tx, y + (1 - p) * 40), line, font=f, fill=color + (int(255 * p),))
        img.alpha_composite(layer)
        y += int(size * gap)
    return y


def frame_base(series, w=W, h=H, safe_top=230):
    img = Image.new("RGBA", (w, h), BG + (255,))
    d = ImageDraw.Draw(img)
    for i in range(h):  # やわらかいグラデーション
        c = tuple(int(BG[k] + (BG2[k] - BG[k]) * i / h) for k in range(3))
        d.line([(0, i), (w, i)], fill=c + (255,))
    acc = ACC[series]
    d.rounded_rectangle([90, safe_top, 90 + d.textlength(SERIES[series], font=font(34)) + 48, safe_top + 62], 31, fill=acc + (255,))
    d.text((114, safe_top + 8), SERIES[series], font=font(34), fill=BG + (255,))
    foot = "AIで、仕事・お金・目標・受験の道筋をつくる" + (f"｜{BRAND}" if BRAND else "")
    f = font(26, False)
    d.text(((w - d.textlength(foot, font=f)) / 2, h - (430 if h == H else 70)), foot, font=f, fill=MUTED + (255,))
    return img, d


CTA_V2 = False  # 2026-11-06〜：販売は自社サイト。①は「申し込めます（先着3名）」、②③④は「サービス一覧へ」


def end_card(series, t):
    img, d = frame_base(series)
    acc = ACC[series]
    if not CTA_V2:
        lines = [SERIES[series] + "は", "プロフィールの", "リンクから"]
    elif series == 1:
        lines = ["①AI化セットは", "プロフィールのリンクから", "申し込めます", "（先着3名）"]
    else:
        lines = ["プロフィールの", "リンクから", "サービス一覧へ"]
    y = text_block(img, d, lines, 600 if len(lines) > 3 else 640, 72 if len(lines) > 3 else 78, t=t * 3)
    p = ease(t * 3 - 1.0)
    if p > 0:
        d.rounded_rectangle([240, y + 40, 840, y + 150], 55, outline=acc + (int(255 * p),), width=5)
        msg = "▲ プロフィールへ"
        d.text(((W - d.textlength(msg, font=font(44))) / 2, y + 66), msg, font=font(44), fill=acc + (int(255 * p),))
    note = "事例は架空です／結果を保証するものではありません"
    d.text(((W - d.textlength(note, font=font(28, False))) / 2, 1300), note, font=font(28, False), fill=MUTED + (255,))
    if CTA_V2:
        n2 = "AIで作成し、運営者が確認しています"
        d.text(((W - d.textlength(n2, font=font(28, False))) / 2, 1350), n2, font=font(28, False), fill=MUTED + (255,))
    return img


def bars(img, d, items, y0, t, acc, unit, maxv, highlight=None):
    f = font(40)
    fv = font(40)
    for i, (label, v) in enumerate(items):
        p = ease(t - i * 0.35)
        if p <= 0:
            continue
        y = y0 + i * 170
        d.text((90, y), label, font=f, fill=WHITE + (int(255 * min(1, p * 1.5)),))
        bw = int(760 * v / maxv * p)
        col = acc if (highlight is None or highlight == i) else (80, 96, 120)
        d.rounded_rectangle([90, y + 62, 90 + max(bw, 8), y + 122], 14, fill=col + (255,))
        txt = f"{v}{unit}"
        d.text((90 + max(bw, 8) + 20, y + 66), txt, font=fv, fill=WHITE + (int(255 * p),))


# ---------- リール ----------
def reel1(t):
    """①：事務作業、月に何時間か数えたことある？"""
    s, acc = 1, ACC[1]
    if t < 3:
        img, d = frame_base(s)
        text_block(img, d, ["事務作業、", "月に何時間か", "数えたことある？"], 640, 96, t=t * 2)
    elif t < 5.5:
        img, d = frame_base(s)
        text_block(img, d, ["数えると、", "AI化する場所が", "見えてくる"], 640, 88, t=(t - 3) * 2.5)
    elif t < 11.5:
        img, d = frame_base(s)
        text_block(img, d, ["例：ある整体院（架空）"], 400, 52, color=MUTED, t=99)
        bars(img, d, [("予約の返信", 15), ("回数券の管理", 4), ("売上の集計", 3)], 560, (t - 5.5) * 1.2, acc, "時間/月", 15)
        if t > 9:
            p = ease((t - 9) / 0.8)
            msg = "合計 約22時間／月"
            d.text(((W - d.textlength(msg, font=font(64))) / 2, 1120), msg, font=font(64), fill=acc + (int(255 * p),))
    elif t < 15:
        img, d = frame_base(s)
        text_block(img, d, ["例：ある整体院（架空）"], 400, 52, color=MUTED, t=99)
        bars(img, d, [("予約の返信", 15), ("回数券の管理", 4), ("売上の集計", 3)], 560, 99, acc, "時間/月", 15, highlight=0)
        text_block(img, d, ["一番大きいところから", "AI化する"], 1110, 70, t=(t - 11.5) * 2)
    elif t < 18.5:
        img, d = frame_base(s)
        text_block(img, d, ["まずは1週間、", "作業と時間を", "書き出そう"], 600, 92, t=(t - 15) * 2.5)
        p = ease((t - 16.5) / 0.6)
        if p > 0:
            for i, it in enumerate(["□ 何の作業？", "□ 1回何分？", "□ 週に何回？"]):
                d.text((300, 1020 + i * 80), it, font=font(50), fill=acc + (int(255 * p),))
    else:
        img = end_card(s, (t - 18.5) / 1.2)
    return img


def reel2(t):
    """③：同じゴールでもルートは1つじゃない"""
    s, acc = 3, ACC[3]
    if t < 3:
        img, d = frame_base(s)
        text_block(img, d, ["目標まで、", "あと何か月？", "今の数字から逆算"], 640, 96, t=t * 2)
    elif t < 9:
        img, d = frame_base(s)
        text_block(img, d, ["ルートは1つじゃない", "例：資格の試験（架空）"], 360, 50, color=MUTED, t=99)
        sx, sy, gx, gy = 170, 1300, 900, 560
        d.ellipse([sx - 22, sy - 22, sx + 22, sy + 22], fill=WHITE + (255,))
        d.text((sx - 50, sy + 36), "スタート", font=font(38), fill=WHITE + (255,))
        d.polygon([(gx, gy - 70), (gx + 70, gy - 45), (gx, gy - 20)], fill=acc + (255,))
        d.line([(gx, gy - 70), (gx, gy + 20)], fill=WHITE + (255,), width=6)
        d.text((gx - 40, gy - 130), "ゴール", font=font(38), fill=WHITE + (255,))
        routes = [("A 独学", (0.15, 0.9)), ("B 講座を使う", (0.5, 0.5)), ("C 得意から", (0.9, 0.15))]
        cols = [acc, (120, 200, 255), (255, 200, 120)]
        for k, (name, (cx, cy)) in enumerate(routes):
            p = ease((t - 3 - k * 1.2) / 1.6)
            if p <= 0:
                continue
            ctrl = (sx + (gx - sx) * cx, sy + (gy - sy) * cy - 120 + k * 60)
            pts = []
            n = int(60 * p) + 1
            for j in range(n):
                u = j / 60
                x = (1 - u) ** 2 * sx + 2 * (1 - u) * u * ctrl[0] + u ** 2 * gx
                y = (1 - u) ** 2 * sy + 2 * (1 - u) * u * ctrl[1] + u ** 2 * gy
                pts.append((x, y))
            if len(pts) > 1:
                d.line(pts, fill=cols[k] + (255,), width=10, joint="curve")
            lx, ly = pts[len(pts) // 2] if len(pts) > 2 else pts[0]
            d.text((lx + 20, ly - 20), name, font=font(40), fill=cols[k] + (255,))
    elif t < 13:
        img, d = frame_base(s)
        text_block(img, d, ["どれを選ぶかは", "「今の現在地」で決まる"], 520, 76, t=(t - 9) * 2)
        p = ease((t - 10.5) / 0.8)
        if p > 0:
            rows = [("使える時間", "平日1時間？休日3時間？"), ("予算", "テキストだけ？講座も？"), ("得意・苦手", "どこから始める？")]
            for i, (a, b) in enumerate(rows):
                y = 860 + i * 130
                d.text((120, y), a, font=font(46), fill=acc + (int(255 * p),))
                d.text((420, y + 4), b, font=font(40, False), fill=WHITE + (int(255 * p),))
    elif t < 18:
        img, d = frame_base(s)
        text_block(img, d, ["数字を入れると、", "道筋が毎月更新される"], 430, 72, t=(t - 13) * 2)
        p = ease((t - 14.5) / 0.8)
        if p > 0:
            d.rounded_rectangle([140, 700, 940, 1260], 30, fill=(32, 52, 82, int(255 * p)))
            d.text((180, 730), "現在地ボード（架空の例）", font=font(38), fill=MUTED + (int(255 * p),))
            q = ease((t - 16) / 0.8)
            now = "80" if q < 0.5 else "130"
            eta = "10か月目ごろ" if q < 0.5 else "8か月目ごろ"
            for i, (a, b) in enumerate([("現在地（累計時間）", now), ("目標", "250"), ("見込み（参考計算）", eta)]):
                y = 820 + i * 130
                d.text((180, y), a, font=font(40, False), fill=WHITE + (int(255 * p),))
                d.text((640, y), b, font=font(48), fill=acc + (int(255 * p),))
            d.text((180, 1200), "※ 見込みは過去の数字を延ばした参考計算", font=font(26, False), fill=MUTED + (int(255 * p),))
    else:
        img = end_card(s, (t - 18) / 1.2)
    return img


def reel3(t):
    """①：AIに入れてはいけない情報3つ"""
    s, acc = 1, ACC[1]
    items = [("1", "お客さんの名前・連絡先"), ("2", "パスワード・ID"), ("3", "カード番号・契約書の原本")]
    if t < 2.8:
        img, d = frame_base(s)
        text_block(img, d, ["業務で使うAIに", "許可なく入れない", "情報 3つ"], 640, 96, t=t * 2)
    elif t < 10:
        img, d = frame_base(s)
        text_block(img, d, ["許可なく入れない情報"], 400, 60, color=MUTED, t=99)
        for i, (n, label) in enumerate(items):
            p = ease((t - 2.8 - i * 2.2) / 0.7)
            if p <= 0:
                continue
            y = 600 + i * 220
            d.ellipse([90, y, 190, y + 100], fill=(255, 107, 107, int(255 * p)))
            d.line([(118, y + 28), (162, y + 72)], fill=WHITE + (int(255 * p),), width=10)
            d.line([(162, y + 28), (118, y + 72)], fill=WHITE + (int(255 * p),), width=10)
            d.text((220, y + 18), label, font=font(56), fill=WHITE + (int(255 * p),))
    elif t < 15.5:
        img, d = frame_base(s)
        text_block(img, d, ["入れる情報は", "必要最小限に"], 480, 92, t=(t - 10) * 2)
        p = ease((t - 11.8) / 0.8)
        if p > 0:
            d.rounded_rectangle([90, 760, 990, 1230], 28, fill=(32, 52, 82, int(255 * p)))
            for i, ln in enumerate(["・使うAIの規約と設定を確認", "・名前を伏せても、組み合わせで", "　個人がわかることがある", "・必要な情報だけを入れる"]):
                d.text((130, 800 + i * 100), ln, font=font(48, False), fill=WHITE + (int(255 * p),))
    else:
        img = end_card(s, (t - 15.5) / 1.2)
    return img


REELS = [("reel-mon-1-business.mp4", reel1, 21.0), ("reel-wed-3-goal.mp4", reel2, 20.5), ("reel-sat-1-business.mp4", reel3, 18.0)]


def music_input(out, dur):
    """背景音楽（2026-11-07〜）。tools/reel_music.js でその場で作る自作曲（雰囲気 tech）。node が無いときは無音。"""
    wav = Path(str(out) + ".music.wav")
    try:
        subprocess.run(["node", str(Path(__file__).with_name("reel_music.js")), "tech", Path(out).stem, str(dur + 0.5), str(wav)],
                       check=True, stdout=subprocess.DEVNULL)
        return ["-i", str(wav)], wav
    except (OSError, subprocess.CalledProcessError):
        return ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"], None


def render_reel(out, fn, dur):
    ain, wav = music_input(out, dur)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           *ain, "-shortest",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(dur * FPS)):
        p.stdin.write(fn(i / FPS).convert("RGB").tobytes())
    p.stdin.close()
    p.wait()
    if wav:
        wav.unlink(missing_ok=True)


# ---------- カルーセル（1080x1350） ----------
CW, CH = 1080, 1350


def slide(series, title, body=None, num=None, note=None, cover=False):
    img, d = frame_base(series, CW, CH, safe_top=70)
    acc = ACC[series]
    if cover:
        y = text_block(img, d, wrap(d, title, font(92), 900), 360, 92, t=99)
        if body:
            text_block(img, d, wrap(d, body, font(48, False), 900), y + 50, 48, color=MUTED, t=99, bold=False)
        if SWIPE:
            d.text((CW - 330, CH - 160), "スワイプ ▶", font=font(40), fill=acc + (255,))
    else:
        y = 210
        if num:
            d.text((90, y), num, font=font(120), fill=acc + (255,))
            y += 150
        y = text_block(img, d, wrap(d, title, font(74), 900), y, 74, t=99, center=False)
        if body:
            for para in body:
                y = text_block(img, d, wrap(d, para, font(52, False), 900), y + 40, 52, t=99, center=False, bold=False, gap=1.45)
    if note:
        f = font(26, False)
        d.text(((CW - d.textlength(note, font=f)) / 2, CH - 130), note, font=f, fill=MUTED + (255,))
    return img.convert("RGB")


def carousel_money():
    s = 2
    n = "一般的な考え方です。個別の商品はおすすめしていません"
    return [
        slide(s, "固定費を\n見直す順番", "毎月かかるお金は、\n見直しやすい順に見るとラク", cover=True),
        slide(s, "通信費", ["スマホ・ネットのプランと、実際に使っているデータ量を並べて比べる", "使っていないオプションがないか確認"], "1", n),
        slide(s, "サブスク", ["毎月払っているサービスを全部書き出す", "この1か月で使ったかどうかで、残すか決める"], "2", n),
        slide(s, "保険", ["保障の内容が重なっていないかを確認する", "見直すときは、保障がなくなる期間を作らない"], "3", n),
        slide(s, "住居費", ["金額が大きいぶん、更新や引っ越しのタイミングで考える", "急いで決めない"], "4", n),
        slide(s, "家計の「今」を見える化", ["②家計・積立の現在地ボードは、数字を入れると目標までの道筋が毎月更新されます", "②家計・積立は\nプロフィールのリンクから"], None, "結果や運用成果を保証するものではありません"),
    ]


def carousel_exam():
    s = 4
    n = "架空の例です。合格を保証するものではありません"
    return [
        slide(s, "模試の結果、\nどう読む？", "点数より大事なのは\n「差」と「次の一手」", cover=True),
        slide(s, "教科ごとに\n「今」と「目安」の差を書く", ["英語 偏差値59（目安60・差-1）", "数学 偏差値52（目安60・差-8）", "国語 偏差値56（目安60・差-4）"], "1", n),
        slide(s, "差が大きい教科から優先する", ["上の例なら、まず数学", "ただし、志望校の配点や出題範囲も合わせて考える", "差が小さい教科は\n「維持しながら少しずつ」"], "2", n),
        slide(s, "同じ会社の\n模試どうしで比べる", ["偏差値は、模試の会社や受ける人で変わる", "違う模試の数字は、そのまま比べない"], "3", n),
        slide(s, "次の模試の目標を\n1つだけ決める", ["例：数学の計算問題を8割取る", "目標が1つだと、毎日の勉強が決めやすい"], "4", n),
        slide(s, "受験までの道筋を見える化", ["④受験ロードマップは、模試の結果を入れると教科別の現在地と次の目標がわかります", "入試の日程・制度は学校などの公式情報で確認を", "④受験ロードマップは\nプロフィールのリンクから"], None, "合格を保証するものではありません"),
    ]


# ---------- スライドをリールにする（全投稿リール化） ----------
def slides_reel(slides, series, cover_sec=2.6, sec=3.8, secs=None):
    """カルーセル用の 1080x1350 スライドを 1080x1920 の縦動画に並べる。
    上 230px・下 340px の安全域の間（y=230〜1580）に置き、切り替えはフェード＋少し上へ。"""
    base, _ = frame_base(series)
    base = base.convert("RGB")
    plan, t0 = [], 0.0
    for i, s in enumerate(slides):
        dur = secs[i] if secs else (cover_sec if i == 0 else sec)  # secs：1枚ごとの秒数（4択クイズ用。2026-11-20〜）
        plan.append((t0, dur, s))
        t0 += dur
    total = t0 + 2.6

    def fn(t):
        if t >= t0:
            return end_card(series, (t - t0) / 1.2)
        img = base.copy()
        for st, dur, s in plan:
            if st <= t < st + dur:
                p = ease((t - st) / 0.45)
                lay = Image.new("RGB", img.size, (0, 0, 0))
                lay.paste(s, (0, 230 + int((1 - p) * 50)))
                mask = Image.new("L", img.size, 0)
                mask.paste(int(255 * p), (0, 230 + int((1 - p) * 50), CW, 230 + int((1 - p) * 50) + CH))
                img.paste(lay, (0, 0), mask)
                break
        return img.convert("RGBA")
    return fn, total


# ---------- ストーリーズ（1080x1920。スタンプは投稿時にアプリで貼る） ----------
STORIES = [
    ("mon", 1, "事務作業、\n月に何時間\nかかってる？", "数えたことがある人は少ないかも"),
    ("tue", 2, "毎月払ってる\nサブスク、\nいくつある？", "全部言えたらすごい"),
    ("wed", 3, "今の目標、\n期限は\n決めてる？", "期限があると逆算できる"),
    ("thu", 4, "模試の結果、\n返ってきたら\n見返してる？", "点数より「差」を見るのがコツ"),
    ("sat", 1, "仕事で\nAI、\n使ってる？", "使う前に確認したいことも"),
]


def story_question(series, q, sub, note=None):
    """1枚目：質問（中央下にアンケートスタンプを貼る余白）。note（2026-12-18〜）は下に小さく出す注意書き。"""
    img, d = frame_base(series, safe_top=250)
    if note:
        fn = font(26, False)
        d.text(((W - d.textlength(note, font=fn)) / 2, H - 385), note, font=fn, fill=MUTED + (255,))
    y = text_block(img, d, q.split("\n"), 420, 96, t=99)
    text_block(img, d, wrap(d, sub, font(42, False), 900), y + 20, 42, color=MUTED, t=99, bold=False)
    d.text(((W - d.textlength("▼ 答えてみてください", font=font(40))) / 2, 1080), "▼ 答えてみてください", font=font(40), fill=ACC[series] + (255,))
    return img.convert("RGB")  # 1160〜1500 はアンケートスタンプ用に空ける


def story_reel(series):
    """2枚目：リールをストーリーズでシェアするときの背景（中央にリールが重なる）。"""
    img, d = frame_base(series, safe_top=250)
    text_block(img, d, ["新しいリールを", "公開しました"], 360, 64, t=99)
    msg = "▲ タップして見る"
    d.text(((W - d.textlength(msg, font=font(44))) / 2, 1370), msg, font=font(44), fill=ACC[series] + (255,))
    return img.convert("RGB")  # 520〜1340 にシェアしたリールを置く


def pinned():
    out = []
    out.append(slide(0, "このアカウントで\nできること", "①経営のAI化 ②家計・積立\n③目標 ④受験の\nロードマップを、AIでつくります", cover=True))
    img, d = frame_base(0, CW, CH, safe_top=70)
    text_block(img, d, ["AIで道筋をつくる、とは"], 220, 66, t=99)
    steps = ["① 今の現在地を知る", "② ゴールまでのルートを作る", "③ 毎月、数字を記録する", "④ 道筋を自動で作り直す"]
    for i, st in enumerate(steps):
        y = 420 + i * 190
        d.rounded_rectangle([140, y, 940, y + 140], 24, fill=(32, 52, 82, 255))
        d.text((190, y + 40), st, font=font(52), fill=WHITE + (255,))
        if i < 3:
            d.text((520, y + 140), "▼", font=font(40), fill=ACC[1] + (255,))
    out.append(img.convert("RGB"))
    out.append(slide(2, "ご利用の前に", None) if False else _notice())
    return out


def _notice():
    img, d = frame_base(0, CW, CH, safe_top=70)
    text_block(img, d, ["ご利用の前に"], 220, 72, t=99)
    lines = ["・結果（売上・資産・目標達成・合格など）を保証するものではありません",
             "・専門家による個別の助言ではありません",
             "・投稿の事例はすべて架空です",
             "・AIで作成し、運営者が確認しています",
             "・受付の状況は、プロフィールのリンク先でご確認ください"]
    y = 420
    for ln in lines:
        y = text_block(img, d, wrap(d, ln, font(44, False), 880), y, 44, t=99, center=False, bold=False, gap=1.45) + 30
    return img.convert("RGB")


def spec_slides(sp):
    s = sp["series"]
    out = [slide(s, sp["cover"][0], sp["cover"][1], cover=True)]
    for i, (title, body) in enumerate(sp["slides"], 1):
        num = None if title[0].isdigit() else str(i)
        out.append(slide(s, title, body, num, sp["note"]))
    return out


def build_w1plus(out, media=True):
    """増量期1週目：content_w1.py の台本からリール・追加ストーリー・投稿表を作る。"""
    import content_w1 as C
    for day, s, q, sub in (C.EXTRA_STORIES if media else []):
        story_question(s, q, sub).save(out / f"story-{day}-1-question.png", optimize=True)
        story_reel(s).save(out / f"story-{day}-2-reel.png", optimize=True)
    for key, sp in (C.REELS.items() if media else []):
        fn, dur = slides_reel(spec_slides(sp), sp["series"])
        render_reel(out / f"reel-{key}.mp4", fn, dur)
    lines = ["# 増量期1週目の投稿表（1日リール3本＋ストーリー1本）", "",
             "時刻：7:30／12:15／20:30。キャプション・ハッシュタグ・代替テキストは、既存5本は `posts.md`、新しい16本は下記。", ""]
    for date, keys, (story, o1, o2) in C.SCHEDULE:
        lines.append(f"## {date}")
        for t, k in zip(C.TIMES, keys):
            f = k if k.startswith("reel-") else f"reel-{k}"
            lines.append(f"- {t}　`{f}.mp4`" + ("" if k.startswith("reel-") else f"（{C.REELS[k]['cover'][0].replace(chr(10), '')}）"))
        lines.append(f"- ストーリー（朝）　`{story}.png`　アンケート：{o1}／{o2}")
        lines.append("")
    lines.append("---")
    lines.append("")
    for key, sp in C.REELS.items():
        lines += [f"## `reel-{key}.mp4`", "**キャプション**", sp["caption"], "",
                  f"※{sp['note']}。" if "保証" not in sp["caption"] else "", "", f"**ハッシュタグ**：{sp['tags']}", "",
                  f"**代替テキスト**：{sp['alt']}", "", "---", ""]
    (out / "schedule-w1plus.md").write_text("\n".join(l for l in lines) + "\n")


def table_slide(series, tb, note):
    """一枚の表（型A）。1080x1350。列幅は中身の長さで配分。"""
    img, d = frame_base(series, CW, CH, safe_top=70)
    acc = ACC[series]
    y = text_block(img, d, wrap(d, tb["title"], font(56), 900), 180, 56, t=99)
    head, rows = tb["head"], tb["rows"]
    n = len(head)
    fs = 36 if n <= 2 else (32 if n == 3 else 30)
    f, fb = font(fs, False), font(fs)
    x0, x1 = 60, CW - 60
    need = [max(d.textlength(str(r[i]), font=fb) for r in [head] + rows) + 36 for i in range(n)]
    while sum(need) > (x1 - x0) and fs > 24:  # 2026-11-13〜：はみ出すときだけ文字を小さくする（はみ出さない表は今までと同じ）
        fs -= 2
        f, fb = font(fs, False), font(fs)
        need = [max(d.textlength(str(r[i]), font=fb) for r in [head] + rows) + 36 for i in range(n)]
    sc = min(1.0, (x1 - x0) / sum(need))
    ws = [w * sc for w in need]
    ws[-1] += (x1 - x0) - sum(ws)
    rh = min(110, int((CH - 260 - (y + 40)) / (len(rows) + 1)))
    y += 30
    d.rounded_rectangle([x0, y, x1, y + rh], 16, fill=acc + (255,))
    x = x0
    for i, h in enumerate(head):
        tw = d.textlength(h, font=fb)
        d.text((x + (ws[i] - tw) / 2, y + (rh - fs) / 2 - 6), h, font=fb, fill=BG + (255,))
        x += ws[i]
    for j, r in enumerate(rows):
        yy = y + rh * (j + 1)
        if j % 2 == 0:
            d.rectangle([x0, yy, x1, yy + rh], fill=(32, 52, 82, 255))
        x = x0
        for i, c in enumerate(r):
            c = str(c)
            col = (255, 107, 107) if c == "×" else (acc if c in ("○", "△") else WHITE)
            ff = fb if (i == 0 or c in ("○", "△", "×")) else f
            tw = d.textlength(c, font=ff)
            tx = x + 18 if (i == 0 and n > 2) else x + (ws[i] - tw) / 2
            d.text((tx, yy + (rh - fs) / 2 - 6), c, font=ff, fill=col + (255,))
            x += ws[i]
    yb = y + rh * (len(rows) + 1) + 40
    if tb.get("foot"):
        text_block(img, d, wrap(d, tb["foot"], font(40), 940), yb, 40, color=acc, t=99)
    if note:
        fn = font(26, False)
        d.text(((CW - d.textlength(note, font=fn)) / 2, CH - 130), note, font=fn, fill=MUTED + (255,))
    return img.convert("RGB")


def level_slide(series, levels, i, q, ans=None, note=None):
    """型H 級別クイズ（2026-11-27〜）。上に級の段階を固定表示し、今の級を色で光らせる。ans があれば答えを出す。"""
    img, d = frame_base(series, CW, CH, safe_top=70)
    acc = ACC[series]
    n, gap = len(levels), 14
    bw = (CW - 120 - gap * (n - 1)) / n
    for j, lab in enumerate(levels):
        x = 60 + j * (bw + gap)
        fill = acc if j == i else ((58, 78, 108) if j < i else (32, 52, 82))
        d.rounded_rectangle([x, 170, x + bw, 262], 18, fill=fill + (255,))
        f = font(42)
        col = BG if j == i else (WHITE if j < i else MUTED)
        d.text((x + (bw - d.textlength(lab, font=f)) / 2, 188), lab, font=f, fill=col + (255,))
    d.text((60, 300), f"{levels[i]}の問題", font=font(40), fill=acc + (255,))
    y = text_block(img, d, wrap(d, q, font(62), 940), 370, 62, t=99, center=False, x=70, gap=1.4)
    if ans:
        lines = wrap(d, ans, font(58), 860)
        h = int(len(lines) * 58 * 1.35) + 120
        top = y + 50
        d.rounded_rectangle([60, top, CW - 60, top + h], 28, outline=acc + (255,), width=6, fill=(26, 44, 70, 255))
        d.text((100, top + 24), "答え", font=font(40), fill=acc + (255,))
        text_block(img, d, lines, top + 84, 58, color=WHITE, t=99, center=False, x=100, gap=1.35)
    if note:
        f = font(26, False)
        d.text(((CW - d.textlength(note, font=f)) / 2, CH - 130), note, font=f, fill=MUTED + (255,))
    return img.convert("RGB")


def pair_slide(series, k, total, a, b, pick=None, why=None, note=None):
    """型I 究極の2択（2026-11-27〜）。AとBを上下に並べ、pick（"A"/"B"）があれば答えを光らせて理由を出す。"""
    img, d = frame_base(series, CW, CH, safe_top=70)
    acc = ACC[series]
    head = f"究極の2択 {k}/{total}"
    d.text(((CW - d.textlength(head, font=font(48))) / 2, 170), head, font=font(48), fill=acc + (255,))
    boxes = [("A", a, 280), ("B", b, 560)]
    for lab, txt, top in boxes:
        on = pick == lab
        off = pick is not None and not on
        fill = (26, 44, 70) if not on else (30, 62, 80)
        d.rounded_rectangle([60, top, CW - 60, top + 230], 30, fill=fill + (255,),
                            outline=(acc if on else (70, 90, 120)) + (255,), width=8 if on else 3)
        d.text((100, top + 70), lab, font=font(84), fill=((90, 105, 128) if off else acc) + (255,))
        lines = wrap(d, txt, font(54), 760)
        ty = top + (230 - len(lines) * 70) / 2
        text_block(img, d, lines, int(ty), 54, color=(MUTED if off else WHITE), t=99, center=False, x=210, gap=1.3)
    if pick is None:
        d.text(((CW - d.textlength("VS", font=font(40))) / 2, 518), "VS", font=font(40), fill=MUTED + (255,))
        msg = "どっち？"
        d.text(((CW - d.textlength(msg, font=font(60))) / 2, 860), msg, font=font(60), fill=WHITE + (255,))
    elif why:
        text_block(img, d, wrap(d, why, font(46), 920), 840, 46, color=acc, t=99, gap=1.35)
    if note:
        f = font(26, False)
        d.text(((CW - d.textlength(note, font=f)) / 2, CH - 130), note, font=f, fill=MUTED + (255,))
    return img.convert("RGB")


ZONE = [(255, 107, 107), (244, 162, 97), (255, 209, 102), (120, 220, 140), (90, 200, 250), (155, 140, 255), (200, 210, 225)]


def zone_slide(series, tb, note, filled=None, hl=None, show_foot=True):
    """型J ゾーン表／型L 書き込み（2026-12-08〜）。1080x1350。
    tb["zone"] が真なら、1列目のセルを段階ごとの色で塗る（あなたはどのゾーン？）。
    filled が数値なら、その行数まで値を出し、残りは空欄（1行ずつ埋めていく）。hl はいま埋めた行を光らせる。"""
    img, d = frame_base(series, CW, CH, safe_top=70)
    acc = ACC[series]
    y = text_block(img, d, wrap(d, tb["title"], font(56), 900), 180, 56, t=99)
    head, rows = tb["head"], tb["rows"]
    n = len(head)
    fs = 36 if n <= 2 else (32 if n == 3 else 30)
    f, fb = font(fs, False), font(fs)
    x0, x1 = 60, CW - 60
    need = [max(d.textlength(str(r[i]), font=fb) for r in [head] + rows) + 36 for i in range(n)]
    while sum(need) > (x1 - x0) and fs > 24:
        fs -= 2
        f, fb = font(fs, False), font(fs)
        need = [max(d.textlength(str(r[i]), font=fb) for r in [head] + rows) + 36 for i in range(n)]
    sc = min(1.0, (x1 - x0) / sum(need))
    ws = [w * sc for w in need]
    extra = ((x1 - x0) - sum(ws)) / n  # 余りは各列に均等に配る（ゾーン表・書き込み）
    ws = [w + extra for w in ws]
    rh = min(110, int((CH - 260 - (y + 40)) / (len(rows) + 1)))
    y += 30
    d.rounded_rectangle([x0, y, x1, y + rh], 16, fill=acc + (255,))
    x = x0
    for i, h in enumerate(head):
        tw = d.textlength(h, font=fb)
        d.text((x + (ws[i] - tw) / 2, y + (rh - fs) / 2 - 6), h, font=fb, fill=BG + (255,))
        x += ws[i]
    for j, r in enumerate(rows):
        yy = y + rh * (j + 1)
        on = hl is not None and j == hl
        if on:
            d.rectangle([x0, yy, x1, yy + rh], fill=(30, 62, 80, 255), outline=acc + (255,), width=4)
        elif j % 2 == 0:
            d.rectangle([x0, yy, x1, yy + rh], fill=(32, 52, 82, 255))
        x = x0
        for i, c in enumerate(r):
            c = str(c)
            if filled is not None and j >= filled and i > 0:
                c = ""
            if tb.get("zone") and i == 0:
                d.rectangle([x + 6, yy + 6, x + ws[0] - 6, yy + rh - 6], fill=ZONE[j % len(ZONE)] + (255,))
                col = BG
            else:
                col = WHITE
            ff = fb if i == 0 else f
            tw = d.textlength(c, font=ff)
            tx = x + 18 if (i == 0 and n > 2 and not tb.get("zone")) else x + (ws[i] - tw) / 2
            d.text((tx, yy + (rh - fs) / 2 - 6), c, font=ff, fill=col + (255,))
            x += ws[i]
    yb = y + rh * (len(rows) + 1) + 40
    if tb.get("foot") and show_foot:
        text_block(img, d, wrap(d, tb["foot"], font(40), 940), yb, 40, color=acc, t=99)
    if note:
        fn = font(26, False)
        d.text(((CW - d.textlength(note, font=fn)) / 2, CH - 130), note, font=fn, fill=MUTED + (255,))
    return img.convert("RGB")


def verdict_color(v):
    if v.startswith("×"):  # 2026-12-25〜 判断クイズ「どこまでOK？」（○△×）
        return (255, 107, 107)
    if v.startswith("△"):
        return (255, 209, 102)
    if v.startswith("○"):
        return (120, 220, 140)
    if "入れない" in v or "やらない" in v:
        return (255, 107, 107)
    if v.startswith("自分"):
        return (255, 209, 102)
    if "AI" in v or "下書き" in v:
        return (90, 200, 250)
    return (120, 220, 140)


def sort_slide(series, title, items, k, show=False, note=None):
    """型K 仕分け（2026-12-08〜）。上にタイトルを固定し、項目を1つずつ出して判定を見せる。下にここまでの結果を小さく並べる。"""
    img, d = frame_base(series, CW, CH, safe_top=70)
    acc = ACC[series]
    y = text_block(img, d, wrap(d, title, font(50), 940), 160, 50, color=WHITE, t=99, gap=1.3)
    item, verdict, why = items[k]
    cnt = f"{k + 1}/{len(items)}"
    d.text(((CW - d.textlength(cnt, font=font(40))) / 2, y + 20), cnt, font=font(40), fill=acc + (255,))
    top = y + 90
    d.rounded_rectangle([60, top, CW - 60, top + 230], 30, fill=(26, 44, 70, 255), outline=(70, 90, 120, 255), width=3)
    lines = wrap(d, item, font(60), 880)
    ty = top + (230 - len(lines) * 80) / 2
    text_block(img, d, lines, int(ty), 60, color=WHITE, t=99, gap=1.3)
    vy = top + 270
    if show:
        vc = verdict_color(verdict)
        fv = font(64)
        tw = d.textlength(verdict, font=fv)
        d.rounded_rectangle([(CW - tw) / 2 - 50, vy, (CW + tw) / 2 + 50, vy + 120], 60, fill=vc + (255,))
        d.text(((CW - tw) / 2, vy + 18), verdict, font=fv, fill=BG + (255,))
        if why:
            text_block(img, d, wrap(d, why, font(42, False), 900), vy + 150, 42, color=MUTED, t=99, bold=False)
    else:
        msg = "どっち？"
        d.text(((CW - d.textlength(msg, font=font(60))) / 2, vy + 24), msg, font=font(60), fill=MUTED + (255,))
    # ここまでの結果（小さく）
    done = items[:k + 1] if show else items[:k]
    yy = CH - 170 - 46 * len(items)
    for it, v, _ in done:
        s = f"{it[:14]}{'…' if len(it) > 14 else ''} → {v}"
        d.text((90, yy), s, font=font(30, False), fill=verdict_color(v) + (255,))
        yy += 46
    if note:
        f = font(26, False)
        d.text(((CW - d.textlength(note, font=f)) / 2, CH - 130), note, font=f, fill=MUTED + (255,))
    return img.convert("RGB")


def timer_reel(sp):
    """型M タイマー付き（2026-12-08〜）。表紙→画面中央のストップウォッチが進み、決めた秒数ごとに1行ずつ出る→合計→まとめ→最後の案内。"""
    s, acc = sp["series"], ACC[sp["series"]]
    base, _ = frame_base(s)
    base = base.convert("RGB")
    cover = slide(s, sp["cover"][0], sp["cover"][1], cover=True)
    outro = slide(s, sp["outro"][0], sp["outro"][1], None, sp["note"])
    c0, total, hold = 2.2, sp["total"], 2.5
    t1 = c0 + total + hold
    t2 = t1 + 2.4

    def paste(im):
        img = base.copy()
        img.paste(im, (0, 230))
        return img.convert("RGBA")

    def fn(t):
        if t < c0:
            return paste(cover)
        if t >= t2:
            return end_card(s, (t - t2) / 1.2)
        if t >= t1:
            return paste(outro)
        e = min(t - c0, total)
        img = base.copy().convert("RGBA")
        d = ImageDraw.Draw(img)
        text_block(img, d, wrap(d, sp["title"], font(56), 940), 330, 56, t=99)
        d.rounded_rectangle([190, 440, 890, 640], 40, fill=(26, 44, 70, 255), outline=acc + (255,), width=6)
        clock = f"0:{int(e):02d}.{int((e % 1) * 10)}"
        fc = font(130)
        d.text(((W - d.textlength(clock, font=fc)) / 2, 450), clock, font=fc, fill=WHITE + (255,))
        y = 700
        for sec, txt in sp["steps"]:
            if e >= sec:
                a = int(255 * ease((e - sec) / 0.4))
                d.text((90, y), f"0:{sec:02d}", font=font(40), fill=acc + (a,))
                for k, line in enumerate(wrap(d, txt, font(48), 760)):
                    d.text((230, y - 4 + k * 64), line, font=font(48), fill=WHITE + (a,))
                y += 64 * len(wrap(d, txt, font(48), 760)) + 36
        if t - c0 >= total:
            a = int(255 * ease((t - c0 - total) / 0.4))
            lines = wrap(d, sp["summary"], font(50), 920)
            yy = max(y + 20, 1230)
            for k, line in enumerate(lines):
                d.text(((W - d.textlength(line, font=font(50))) / 2, yy + k * 66), line, font=font(50), fill=acc + (a,))
        f = font(26, False)
        d.text(((W - d.textlength(sp["note"], font=f)) / 2, 1450), sp["note"], font=f, fill=MUTED + (255,))
        return img
    return fn, t2 + 2.6

GROUP_COLOR = {"stop": (255, 107, 107), "do": (120, 220, 140), "skip": (255, 209, 102), "ai": (90, 200, 250), "human": (255, 209, 102)}


def three_slide(series, title, groups, k, note=None, foot=None):
    """型O 3分類リスト（2026-12-18〜）。1080x1350。上にタイトル、3つの分類（ラベル＋3〜4行）を上から順に出す。k は出す分類の数。"""
    img, d = frame_base(series, CW, CH, safe_top=70)
    y = text_block(img, d, wrap(d, title, font(52), 940), 160, 52, t=99, gap=1.25) + 20
    fi = font(36, False)
    for gi, (label, ck, items) in enumerate(groups):
        col = GROUP_COLOR[ck]
        if gi >= k:
            col = (60, 76, 100)
        fl = font(40)
        tw = d.textlength(label, font=fl)
        d.rounded_rectangle([60, y, 60 + tw + 60, y + 66], 33, fill=col + (255,))
        d.text((90, y + 6), label, font=fl, fill=BG + (255,))
        y += 82
        for it in items:
            lines = wrap(d, it, fi, 860)
            for li, line in enumerate(lines):
                if gi < k:
                    if li == 0:
                        d.text((80, y), "・", font=fi, fill=col + (255,))
                    d.text((120, y), line, font=fi, fill=WHITE + (255,))
                y += 50
            y += 4
        y += 22
    if foot and k >= len(groups):
        ff = font(30, False)
        for line in wrap(d, foot, ff, 940):
            d.text(((CW - d.textlength(line, font=ff)) / 2, y), line, font=ff, fill=MUTED + (255,))
            y += 42
    if note:
        f = font(26, False)
        d.text(((CW - d.textlength(note, font=f)) / 2, CH - 130), note, font=f, fill=MUTED + (255,))
    return img.convert("RGB")


def bingo_slide(series, title, cells, filled, line=None, note=None, foot=None):
    """型P ビンゴ表（2026-12-18〜）。1080x1350。3×3 のマス。filled はマスを埋めた数（真ん中→残りの順ではなく左上から）。line は光らせる行（0〜2）。"""
    img, d = frame_base(series, CW, CH, safe_top=70)
    acc = ACC[series]
    y = text_block(img, d, wrap(d, title, font(54), 940), 170, 54, t=99, gap=1.25) + 30
    x0, cw, chh = 75, 310, 250
    fc = font(36)
    for i in range(9):
        r, c = divmod(i, 3)
        bx, by = x0 + c * cw, y + r * chh
        on = line is not None and r == line
        d.rounded_rectangle([bx + 6, by + 6, bx + cw - 6, by + chh - 6], 22,
                            fill=(30, 62, 80, 255) if on else (26, 44, 70, 255),
                            outline=(acc if (on or i == 4) else (70, 90, 120)) + (255,), width=6 if on else 3)
        if i < filled:
            lines = wrap(d, cells[i], fc, cw - 50)
            ty = by + (chh - len(lines) * 48) / 2 - 4
            for ln in lines:
                d.text((bx + (cw - d.textlength(ln, font=fc)) / 2, ty), ln, font=fc, fill=WHITE + (255,))
                ty += 48
        elif i == 4 and filled == 0:
            m = "まん中"
            d.text((bx + (cw - d.textlength(m, font=fc)) / 2, by + chh / 2 - 26), m, font=fc, fill=acc + (255,))
    yb = y + 3 * chh + 30
    if foot:
        text_block(img, d, wrap(d, foot, font(40), 940), yb, 40, color=acc, t=99)
    if note:
        f = font(26, False)
        d.text(((CW - d.textlength(note, font=f)) / 2, CH - 130), note, font=f, fill=MUTED + (255,))
    return img.convert("RGB")


def spec_slides_w2(sp):
    s = sp["series"]
    out = [slide(s, sp["cover"][0], sp["cover"][1], cover=True)]
    if sp.get("kind") == "zone":  # 型J ゾーン表（2026-12-08〜）：表紙→色分けの表
        out.append(zone_slide(s, sp["table"], sp["note"]))
        return out
    if sp.get("kind") == "fill":  # 型L 書き込み（2026-12-08〜）：表紙→空の表→1行ずつ埋める
        n = len(sp["table"]["rows"])
        out.append(zone_slide(s, sp["table"], sp["note"], filled=0, show_foot=False))
        for i in range(n):
            out.append(zone_slide(s, sp["table"], sp["note"], filled=i + 1, hl=i, show_foot=(i == n - 1)))
        return out
    if sp.get("kind") == "sort":  # 型K 仕分け（2026-12-08〜）：表紙→（項目→判定）×項目数→まとめ
        for k in range(len(sp["items"])):
            out.append(sort_slide(s, sp["title"], sp["items"], k, False, sp["note"]))
            out.append(sort_slide(s, sp["title"], sp["items"], k, True, sp["note"]))
        out.append(slide(s, sp["outro"][0], sp["outro"][1], None, sp["note"]))
        return out
    if sp.get("kind") == "three":  # 型O 3分類リスト（2026-12-18〜）：表紙→分類を1つずつ足す→全体
        for k in range(1, len(sp["groups"]) + 1):
            out.append(three_slide(s, sp["title"], sp["groups"], k, sp["note"], sp.get("foot")))
        return out
    if sp.get("kind") == "bingo":  # 型P ビンゴ表（2026-12-18〜）：表紙→空のマス→3マスずつ埋める→1列を光らせる
        for n in (0, 3, 6, 9):
            out.append(bingo_slide(s, sp["title"], sp["cells"], n, None, sp["note"]))
        out.append(bingo_slide(s, sp["title"], sp["cells"], 9, 1, sp["note"], sp["foot"]))
        return out
    if sp.get("kind") == "table":
        out.append(table_slide(s, sp["table"], sp["note"]))
        return out
    if sp.get("kind") == "quiz":  # 型E 4択クイズ（2026-11-20〜）：表紙→A〜Dの表→答え
        out.append(table_slide(s, sp["table"], sp["note"]))
        out.append(slide(s, sp["answer"][0], sp["answer"][1], None, sp["note"]))
        return out
    if sp.get("kind") == "levels":  # 型H 級別クイズ（2026-11-27〜）：表紙→（問題→答え）×級の数
        labs = [lv[0] for lv in sp["levels"]]
        for i, (_, q, a) in enumerate(sp["levels"]):
            out.append(level_slide(s, labs, i, q, None, sp["note"]))
            out.append(level_slide(s, labs, i, q, a, sp["note"]))
        return out
    if sp.get("kind") == "choice2":  # 型I 究極の2択（2026-11-27〜）：表紙→（2択→答え）×問題数→まとめ
        n = len(sp["pairs"])
        for k, (a, b, pick, why) in enumerate(sp["pairs"], 1):
            out.append(pair_slide(s, k, n, a, b, None, None, sp["note"]))
            out.append(pair_slide(s, k, n, a, b, pick, why, sp["note"]))
        out.append(slide(s, sp["outro"][0], sp["outro"][1], None, sp["note"]))
        return out
    total = len(sp["slides"])
    for i, (title, body) in enumerate(sp["slides"], 1):
        fr = sp.get("frac")
        if fr:
            k = total if fr is True else fr
            num = f"{i}/{k}" if i <= k else None
        else:
            num = None if title[0].isdigit() else str(i)
        out.append(slide(s, title, body, num, sp["note"]))
    return out


def build_w2(out, content="content_w2", only=None):
    """増量期2週目以降：content_wN.py の台本からリール・ストーリー画像を作る。
    表（型A）は表紙2.2秒＋表を7.5秒静止＋最後の案内2.6秒。最後の案内は CTA_V2（自社サイト）。"""
    import importlib
    global CTA_V2
    CTA_V2 = True
    C = importlib.import_module(content)
    for name, s, q, sub in C.STORIES:
        if only and name not in only:
            continue
        im = story_question(s, q, sub, getattr(C, "STORY_NOTE", None))
        im.save(out / f"{name}.png", optimize=True)
        im.save(out / f"{name}.jpg", quality=92)
    for key, sp in C.REELS.items():
        if only and key not in only:
            continue
        if sp.get("kind") == "timer":  # 型M（2026-12-08〜）：動くタイマーのため専用の描画
            fn, dur = timer_reel(sp)
            render_reel(out / f"reel-{key}.mp4", fn, dur)
            print("rendered", key, f"{dur:.1f}s")
            continue
        sl = spec_slides_w2(sp)
        if sp.get("kind") == "table":
            fn, dur = slides_reel(sl, sp["series"], cover_sec=2.2, sec=7.5)
        elif sp.get("kind") == "quiz":
            fn, dur = slides_reel(sl, sp["series"], secs=[2.2, 6.5, 4.2])
        elif sp.get("kind") == "levels":  # 問題2.6秒→答え1.6秒（最後の級の答えだけ2.4秒）
            n = len(sp["levels"])
            secs = [2.2] + sum(([2.6, 2.4 if i == n - 1 else 1.6] for i in range(n)), [])
            fn, dur = slides_reel(sl, sp["series"], secs=secs)
        elif sp.get("kind") == "zone":  # 型J：表紙2.2秒→ゾーン表8秒
            fn, dur = slides_reel(sl, sp["series"], secs=[2.2, 8.0])
        elif sp.get("kind") == "fill":  # 型L：表紙2.2秒→空の表1.2秒→1行1.4秒（最後の行は3.5秒）
            n = len(sp["table"]["rows"])
            secs = [2.2, 1.2] + [1.4] * (n - 1) + [3.5]
            fn, dur = slides_reel(sl, sp["series"], secs=secs)
        elif sp.get("kind") == "sort":  # 型K：表紙2.2秒→（項目1.5秒→判定1.4秒）×項目数→まとめ2.6秒
            secs = [2.2] + [1.5, 1.4] * len(sp["items"]) + [2.6]
            fn, dur = slides_reel(sl, sp["series"], secs=secs)
        elif sp.get("kind") == "three":  # 型O：表紙2.2秒→分類1つ目2.4秒→2つ目2.4秒→全体6.5秒（静止して読ませる）
            fn, dur = slides_reel(sl, sp["series"], secs=[2.2, 2.4, 2.4, 6.5])
        elif sp.get("kind") == "bingo":  # 型P：表紙2.2秒→空のマス1.0秒→3マスずつ1.8秒×3→1列を光らせて3.5秒
            fn, dur = slides_reel(sl, sp["series"], secs=[2.2, 1.0, 1.8, 1.8, 1.8, 3.5])
        elif sp.get("kind") == "choice2":  # 2択2.6秒→答え2.2秒、最後にまとめ2.8秒
            secs = [2.2] + [2.6, 2.2] * len(sp["pairs"]) + [2.8]
            fn, dur = slides_reel(sl, sp["series"], secs=secs)
        else:
            fn, dur = slides_reel(sl, sp["series"])
        render_reel(out / f"reel-{key}.mp4", fn, dur)
        print("rendered", key, f"{dur:.1f}s")


def main():
    global BRAND
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--brand", default="")
    ap.add_argument("--only", default="all")
    ap.add_argument("--keys", default="")
    a = ap.parse_args()
    BRAND = a.brand
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.only in ("all", "images"):
        for i, im in enumerate(pinned(), 1):
            im.save(out / f"pinned-{i}.png", optimize=True)
        for day, s, q, sub in STORIES:
            story_question(s, q, sub).save(out / f"story-{day}-1-question.png", optimize=True)
            story_reel(s).save(out / f"story-{day}-2-reel.png", optimize=True)
    if a.only == "w1plus":
        build_w1plus(out)
        return
    if a.only.startswith("content_w"):  # 例: --only content_w2 [--keys b2-sort,m2-cal]
        build_w2(out, a.only, set(a.keys.split(",")) if a.keys else None)
        return
    if a.only in ("all", "reels"):
        reels = list(REELS)
        reels.append(("reel-tue-2-money.mp4",) + slides_reel(carousel_money(), 2))
        reels.append(("reel-thu-4-exam.mp4",) + slides_reel(carousel_exam(), 4))
        for name, fn, dur in reels:
            render_reel(out / name, fn, dur)


if __name__ == "__main__":
    main()
