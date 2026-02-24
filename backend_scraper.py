import os
import re
import sqlite3
import threading
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

import requests
from bs4 import BeautifulSoup
from PIL import Image
from io import BytesIO


BASE_URL = "http://heroworld.gamerhome.com"
NEWS_URL_TEMPLATE = BASE_URL + "/news.php?id={id}"
LIST_URL_TEMPLATE = BASE_URL + "/?page={page}"

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "gamenews.db")
H3_IMAGE_ROOT = os.path.join(os.path.dirname(__file__), "data", "h3_images")

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
os.makedirs(H3_IMAGE_ROOT, exist_ok=True)


@dataclass
class Article:
    """
    仅保留用户需要的字段：标题、内容、时间（以及 URL / ID 作为主键）。
    其它字段可以按需再扩展。
    """

    id: int
    url: str
    title: str
    updated_at: Optional[str]
    content_html: str
    content_text: str


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY,
            url TEXT UNIQUE,
            title TEXT,
            updated_at TEXT,
            content_html TEXT,
            content_text TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            modified_at TEXT DEFAULT (datetime('now'))
        )
        """
    )
    conn.commit()
    conn.close()


def fetch(url: str) -> str:
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
        resp.encoding = "utf-8"
    return resp.text


def parse_article(html: str, article_id: int) -> Article:
    soup = BeautifulSoup(html, "lxml")

    title_tag = soup.find(["h1", "h2"])
    title = title_tag.get_text(strip=True) if title_tag else f"news {article_id}"

    # 解析时间（更新时间），格式大致为“XXX 更新于 2026-02-03 00:11”
    updated_at = None
    meta_text = ""
    h1 = soup.find("h1")
    if h1 and h1.find_next("p"):
        meta_text = h1.find_next("p").get_text(" ", strip=True)
    m = re.search(r"更新于\s+([\d\-:\s]+)", meta_text)
    if m:
        updated_at = m.group(1).strip()

    # ── 提取正文：从第一个 <h1> 开始，保留其后续所有兄弟 ──
    body = soup.body or soup
    anchor = body.find("h1") or body.find("h2")

    if anchor:
        from bs4 import Tag as _Tag
        parts: List[str] = []
        node = anchor
        while node:
            parts.append(str(node))
            node = node.next_sibling
        raw_content = "".join(parts)
    else:
        raw_content = body.decode_contents()

    # 移除 albumimg、QQ 群图片、script/style
    frag = BeautifulSoup(raw_content, "lxml")
    for img in frag.find_all("img", class_="albumimg"):
        img.decompose()
    for img in frag.find_all("img"):
        if "idqqimg" in (img.get("src") or ""):
            img.decompose()
    for tag in frag.find_all(["script", "style"]):
        tag.decompose()

    main_html = (frag.body or frag).decode_contents().strip()

    # 截断"网站最近更新"标记之后的内容
    split_marker = "网站最近更新："
    if split_marker in main_html:
        main_html = main_html.split(split_marker, 1)[0]

    content_text = BeautifulSoup(main_html, "lxml").get_text("\n", strip=True)

    return Article(
        id=article_id,
        url=NEWS_URL_TEMPLATE.format(id=article_id),
        title=title,
        updated_at=updated_at,
        content_html=main_html,
        content_text=content_text,
    )


def save_article(article: Article) -> None:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO articles (id, url, title, updated_at, content_html, content_text, modified_at)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(id) DO UPDATE SET
            url=excluded.url,
            title=excluded.title,
            updated_at=excluded.updated_at,
            content_html=excluded.content_html,
            content_text=excluded.content_text,
            modified_at=datetime('now')
        """,
        (
            article.id,
            article.url,
            article.title,
            article.updated_at,
            article.content_html,
            article.content_text,
        ),
    )

    conn.commit()
    conn.close()


def scrape_article(article_id: int) -> None:
    url = NEWS_URL_TEMPLATE.format(id=article_id)
    try:
        html = fetch(url)
    except Exception:
        return

    article = parse_article(html, article_id)
    save_article(article)


def scrape_all_existing(max_id: int = 1976, min_id: int = 1) -> None:
    init_db()
    for article_id in range(max_id, min_id - 1, -1):
        scrape_article(article_id)


def get_known_article_ids() -> List[int]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM articles")
    rows = cur.fetchall()
    conn.close()
    return [int(r["id"]) for r in rows]


def poll_latest(interval_seconds: int = 10) -> None:
    init_db()
    while True:
        try:
            html = fetch(LIST_URL_TEMPLATE.format(page=1))
            ids = sorted(
                {int(m.group(1)) for m in re.finditer(r"news\.php\?id=(\d+)", html)},
                reverse=True,
            )
            known = set(get_known_article_ids())
            for article_id in ids:
                if article_id not in known:
                    scrape_article(article_id)
        except Exception:
            pass
        time.sleep(interval_seconds)


def start_polling_in_background(interval_seconds: int = 10) -> None:
    t = threading.Thread(target=poll_latest, args=(interval_seconds,), daemon=True)
    t.start()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="HeroWorld 全站采集脚本")
    parser.add_argument(
        "--all",
        action="store_true",
        help="采集现有的所有详情页（默认 ID 1–1976）",
    )
    parser.add_argument(
        "--from-id",
        type=int,
        default=1,
        help="采集的最小 ID（包含），配合 --all 使用",
    )
    parser.add_argument(
        "--to-id",
        type=int,
        default=1976,
        help="采集的最大 ID（包含），配合 --all 使用",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="以 10 秒轮询方式监控 page=1 最新详情",
    )

    args = parser.parse_args()

    if args.all:
        scrape_all_existing(max_id=args.to_id, min_id=args.from_id)

    if args.watch:
        start_polling_in_background(10)
        while True:
            time.sleep(3600)

import os
import re
import sqlite3
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional, Tuple

import requests
from bs4 import BeautifulSoup
from PIL import Image
from io import BytesIO


BASE_URL = "http://heroworld.gamerhome.com"
NEWS_URL_TEMPLATE = BASE_URL + "/news.php?id={id}"
LIST_URL_TEMPLATE = BASE_URL + "/?page={page}"

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "gamenews.db")
IMAGE_ROOT = os.path.join(os.path.dirname(__file__), "data", "images")

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
os.makedirs(IMAGE_ROOT, exist_ok=True)


@dataclass
class Article:
    id: int
    url: str
    title: str
    category: Optional[str]
    author: Optional[str]
    updated_at: Optional[str]
    content_html: str
    content_text: str


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY,
            url TEXT UNIQUE,
            title TEXT,
            category TEXT,
            author TEXT,
            updated_at TEXT,
            content_html TEXT,
            content_text TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            modified_at TEXT DEFAULT (datetime('now'))
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id INTEGER,
            url TEXT,
            local_path TEXT,
            width INTEGER,
            height INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(article_id, url),
            FOREIGN KEY(article_id) REFERENCES articles(id) ON DELETE CASCADE
        )
        """
    )
    conn.commit()
    conn.close()


def fetch(url: str) -> str:
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    # 站点为简体中文，通常使用 utf-8
    if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
        resp.encoding = "utf-8"
    return resp.text


def parse_article(html: str, article_id: int) -> Article:
    soup = BeautifulSoup(html, "lxml")

    # 标题：通常是第一个 <h1> 或 <h2>
    title_tag = soup.find(["h1", "h2"])
    title = title_tag.get_text(strip=True) if title_tag else f"news {article_id}"

    # 分类与作者、时间：页面结构大致如 “xxx - 分类 - 英雄世界”
    category = None
    if soup.title and soup.title.string:
        parts = soup.title.string.split("-")
        if len(parts) >= 2:
            category = parts[-2].strip()

    meta_text = ""
    h1 = soup.find("h1")
    if h1 and h1.find_next("p"):
        meta_text = h1.find_next("p").get_text(" ", strip=True)
    author = None
    updated_at = None
    m = re.search(r"(\S+)\s+更新于\s+([\d\-:\s]+)", meta_text)
    if m:
        author = m.group(1)
        updated_at = m.group(2).strip()

    # 主体内容：剪掉“网站最近更新”之后的部分
    content_root = soup.body or soup
    html_str = str(content_root)
    split_marker = "网站最近更新："
    if split_marker in html_str:
        html_str = html_str.split(split_marker, 1)[0]
        content_root = BeautifulSoup(html_str, "lxml")

    main_html = ""
    article_node = content_root
    body = article_node.find("body")
    if body:
        article_node = body

    # 保留标题、段落、列表、图片
    keep_tags = {"h1", "h2", "h3", "p", "ul", "ol", "li", "img", "blockquote"}
    fragments: List[str] = []
    for tag in article_node.descendants:
        if getattr(tag, "name", None) in keep_tags:
            fragments.append(str(tag))
    main_html = "\n".join(fragments)

    # 文本内容
    content_text = article_node.get_text("\n", strip=True)

    return Article(
        id=article_id,
        url=NEWS_URL_TEMPLATE.format(id=article_id),
        title=title,
        category=category,
        author=author,
        updated_at=updated_at,
        content_html=main_html,
        content_text=content_text,
    )


def compress_and_save_image(article_id: int, img_url: str, index: int) -> Optional[Tuple[str, int, int]]:
    try:
        resp = requests.get(img_url, timeout=20)
        resp.raise_for_status()
    except Exception:
        return None

    try:
        img = Image.open(BytesIO(resp.content))
    except Exception:
        return None

    img = img.convert("RGB")
    # 简单限制尺寸，避免过大
    max_size = (1280, 1280)
    img.thumbnail(max_size)

    filename = f"{article_id}_{index}.jpg"
    local_path = os.path.join(IMAGE_ROOT, filename)
    img.save(local_path, format="JPEG", quality=75, optimize=True)
    width, height = img.size
    # 返回相对路径，方便前端使用
    rel_path = os.path.relpath(local_path, os.path.dirname(__file__))
    return rel_path.replace("\\", "/"), width, height


def save_article(article: Article, images: List[Tuple[str, str, int, int]]) -> None:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO articles (id, url, title, category, author, updated_at, content_html, content_text, modified_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(id) DO UPDATE SET
            url=excluded.url,
            title=excluded.title,
            category=excluded.category,
            author=excluded.author,
            updated_at=excluded.updated_at,
            content_html=excluded.content_html,
            content_text=excluded.content_text,
            modified_at=datetime('now')
        """,
        (
            article.id,
            article.url,
            article.title,
            article.category,
            article.author,
            article.updated_at,
            article.content_html,
            article.content_text,
        ),
    )

    for img_url, local_path, width, height in images:
        cur.execute(
            """
            INSERT INTO images (article_id, url, local_path, width, height)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(article_id, url) DO UPDATE SET
                local_path=excluded.local_path,
                width=excluded.width,
                height=excluded.height
            """,
            (article.id, img_url, local_path, width, height),
        )

    conn.commit()
    conn.close()


def scrape_article(article_id: int) -> None:
    url = NEWS_URL_TEMPLATE.format(id=article_id)
    try:
        html = fetch(url)
    except Exception:
        return

    article = parse_article(html, article_id)

    soup = BeautifulSoup(html, "lxml")
    imgs = []
    seen = set()
    index = 0
    for img in soup.find_all("img"):
        src = img.get("src")
        if not src:
            continue
        if src.startswith("//"):
            full = "http:" + src
        elif src.startswith("http://") or src.startswith("https://"):
            full = src
        else:
            full = BASE_URL + "/" + src.lstrip("./")
        if full in seen:
            continue
        seen.add(full)
        res = compress_and_save_image(article_id, full, index)
        index += 1
        if res:
            rel_path, w, h = res
            imgs.append((full, rel_path, w, h))

    save_article(article, imgs)


def scrape_all_existing(max_id: int = 1976, min_id: int = 1) -> None:
    init_db()
    for article_id in range(max_id, min_id - 1, -1):
        scrape_article(article_id)


def get_known_article_ids() -> List[int]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id FROM articles")
    rows = cur.fetchall()
    conn.close()
    return [r["id"] for r in rows]


def poll_latest(interval_seconds: int = 10) -> None:
    """
    每 10 秒抓取首页(page=1) 的最新详情页，如果数据库中不存在则立即采集。
    运行方式：在单独线程中调用，或直接在 main 中调用。
    """
    init_db()
    while True:
        try:
            html = fetch(LIST_URL_TEMPLATE.format(page=1))
            ids = sorted(
                {int(m.group(1)) for m in re.finditer(r"news\.php\?id=(\d+)", html)},
                reverse=True,
            )
            known = set(get_known_article_ids())
            for article_id in ids:
                if article_id not in known:
                    scrape_article(article_id)
        except Exception:
            pass
        time.sleep(interval_seconds)


def start_polling_in_background(interval_seconds: int = 10) -> None:
    t = threading.Thread(target=poll_latest, args=(interval_seconds,), daemon=True)
    t.start()


# ============================================================
# H3 资料页采集（/h3/xxx.html）
# ============================================================

# 从 heroworld_news.md 里提取出的全部 H3 资料页 URL
H3_PAGES = {
    # --- 兵种 ---
    "兵种-城堡": 183, "兵种-壁垒": 184, "兵种-塔楼": 185, "兵种-地狱": 186,
    "兵种-墓园": 187, "兵种-地下城": 188, "兵种-据点": 189, "兵种-要塞": 190,
    "兵种-元素": 191, "兵种-中立": 207, "兵种-WOG": 208,
    # --- 兵种附加 ---
    "兵种附加-战争机器": 301, "兵种附加-生物强化与经验系统": 313,
    "兵种附加-平衡变动": 314, "兵种附加-野兵加强": 315,
    "兵种附加-其它变动": 316, "兵种附加-追随者": 317,
    # --- 指挥官 ---
    "指挥官-基本描述": 302, "指挥官-基本技能": 303, "指挥官-特殊技能": 304,
    "指挥官-指挥官加强": 305, "指挥官-指挥官宝物": 306,
    # --- 英雄 ---
    "英雄-城堡": 239, "英雄-壁垒": 240, "英雄-塔楼": 241, "英雄-地狱": 242,
    "英雄-墓园": 243, "英雄-地下城": 244, "英雄-据点": 245, "英雄-要塞": 246,
    "英雄-元素": 247, "英雄-其它": 248,
    # --- 英雄附加 ---
    "英雄附加-属性详解": 300, "英雄附加-技能": 209, "英雄附加-宝物": 227,
    "英雄附加-组合宝物": 228, "英雄附加-卷轴": 226, "英雄附加-英雄平衡变动": 249,
    "英雄附加-特技加强": 250, "英雄附加-中立英雄": 251,
    # --- 魔法 ---
    "魔法-土系魔法": 222, "魔法-水系魔法": 223, "魔法-火系魔法": 224,
    "魔法-气系魔法": 225, "魔法-出现概率": 330, "魔法-失明": 220,
    "魔法-火盾": 221, "魔法-催眠": 331,
    # --- 城镇建筑 ---
    "城镇建筑-城堡": 210, "城镇建筑-壁垒": 211, "城镇建筑-塔楼": 212,
    "城镇建筑-地狱": 213, "城镇建筑-墓园": 214, "城镇建筑-地下城": 215,
    "城镇建筑-据点": 216, "城镇建筑-要塞": 217, "城镇建筑-元素": 218,
    # --- 野外设施 ---
    "野外设施-兵种招募地": 192, "野外设施-宝屋": 193, "野外设施-资源和矿藏": 194,
    "野外设施-水面目标": 195, "野外设施-英雄增强": 196, "野外设施-其它": 197,
    "野外设施-WOG": 198,
    # --- 建筑附加 ---
    "建筑附加-城镇": 321, "建筑附加-城防系统": 319, "建筑附加-地形与移动力": 320,
    "建筑附加-拆城重建": 308, "建筑附加-秘银": 201, "建筑附加-宝物车间": 322,
    "建筑附加-死亡之屋": 199, "建筑附加-翡翠之塔": 200, "建筑附加-斯芬克斯": 202,
    "建筑附加-钓鱼魔井": 203, "建筑附加-旧货商人": 204,
    "建筑附加-女巫小屋加强": 205, "建筑附加-关卡": 206,
    # --- BUG ---
    "BUG-无限移动力": 219, "BUG-无限升级": 325, "BUG-双C": 326,
    "BUG-其它BUG": 327, "BUG-WOG Bug": 312,
    # --- 其它 ---
    "其它-常见问题": 328, "其它-游戏秘技": 318, "其它-快捷键": 324,
    "其它-小技巧": 323,
    # --- WOG 其它 ---
    "WOG其它-WOG设置选项": 307, "WOG其它-分兵与分宝": 309,
    "WOG其它-其它功能": 310, "WOG其它-功能图解": 311,
    "WOG其它-WOG小技巧": 329,
    # --- 光复战役 ---
    "光复战役-国王万岁": 257, "光复战役-地下城与恶魔": 255,
    "光复战役-战争的破坏": 256, "光复战役-王后万岁": 252,
    "光复战役-父亲之歌": 254, "光复战役-解放": 253, "光复战役-不满的种子": 258,
    # --- 末日战役 ---
    "末日战役-末日之刃": 259, "末日战役-王位之战": 261, "末日战役-龙之血": 262,
    "末日战役-烽火连天": 263, "末日战役-屠龙英雄": 264, "末日战役-勇往直前": 265,
    # --- 阴影战役 ---
    "阴影战役-踏上征途": 266, "阴影战役-光辉岁月": 267, "阴影战役-勇者无敌": 268,
    "阴影战役-丛林勇士": 269, "阴影战役-死亡阴影": 270, "阴影战役-天使联盟": 271,
    "阴影战役-邪恶重现": 273,
    # --- 历代记 ---
    "历代记-废墟战神": 274, "历代记-征服地狱": 277, "历代记-驯兽师的反抗": 280,
    "历代记-世界之树": 283, "历代记-炽热星球": 285, "历代记-元素之主": 287,
    "历代记-龙之抗争": 290, "历代记-寒冰之剑": 294,
    # --- 追随神迹 ---
    "追随神迹-神之苏醒": 297, "追随神迹-撒马利亚人": 298, "追随神迹-探险生涯": 299,
}

# 原站左侧目录顺序（用于 API 返回分类与列表排序）
H3_CATEGORY_ORDER = [
    "兵种", "兵种附加", "指挥官", "英雄", "英雄附加", "魔法",
    "城镇建筑", "野外设施", "建筑附加", "BUG", "WOG其它",
    "光复战役", "末日战役", "阴影战役", "历代记", "追随神迹", "其它",
]

H3_URL_TEMPLATE = BASE_URL + "/h3/{page_id}.html"


def init_h3_table() -> None:
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS h3_pages (
            page_id INTEGER PRIMARY KEY,
            category TEXT,
            name TEXT,
            url TEXT UNIQUE,
            title TEXT,
            updated_at TEXT,
            content_html TEXT,
            content_text TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            modified_at TEXT DEFAULT (datetime('now'))
        )
        """
    )
    conn.commit()
    conn.close()


def download_h3_image(page_id: int, img_url: str, index: int) -> Optional[str]:
    """下载 H3 资料页的图片，保留原始格式（GIF/PNG 不转换），返回相对路径。"""
    try:
        resp = requests.get(img_url, timeout=20)
        resp.raise_for_status()
    except Exception:
        return None

    # 检测原始格式
    raw = resp.content
    is_gif = raw[:3] == b"GIF"
    is_png = raw[:4] == b"\x89PNG"

    # GIF 和 PNG 直接原样保存（保留动画 / 透明度）
    if is_gif:
        filename = f"h3_{page_id}_{index}.gif"
        local_path = os.path.join(H3_IMAGE_ROOT, filename)
        with open(local_path, "wb") as f:
            f.write(raw)
        return os.path.relpath(local_path, os.path.dirname(__file__)).replace("\\", "/")

    if is_png:
        filename = f"h3_{page_id}_{index}.png"
        local_path = os.path.join(H3_IMAGE_ROOT, filename)
        with open(local_path, "wb") as f:
            f.write(raw)
        return os.path.relpath(local_path, os.path.dirname(__file__)).replace("\\", "/")

    # 其他格式尝试用 PIL 压缩为 JPEG
    try:
        img = Image.open(BytesIO(raw))
        img = img.convert("RGB")
        img.thumbnail((1280, 1280))
        filename = f"h3_{page_id}_{index}.jpg"
        local_path = os.path.join(H3_IMAGE_ROOT, filename)
        img.save(local_path, format="JPEG", quality=75, optimize=True)
        return os.path.relpath(local_path, os.path.dirname(__file__)).replace("\\", "/")
    except Exception:
        # 无法识别，原样保存
        ext = img_url.rsplit(".", 1)[-1][:4] if "." in img_url else "bin"
        filename = f"h3_{page_id}_{index}.{ext}"
        local_path = os.path.join(H3_IMAGE_ROOT, filename)
        with open(local_path, "wb") as f:
            f.write(raw)
        return os.path.relpath(local_path, os.path.dirname(__file__)).replace("\\", "/")


def resolve_h3_img_url(src: str, page_id: int) -> str:
    """将 H3 页面里的 img src 转成完整 URL。"""
    if src.startswith("//"):
        return "http:" + src
    if src.startswith("http://") or src.startswith("https://"):
        return src
    # ../xxx 相对路径：相对于 h3/ 的上级即站点根目录
    if src.startswith("../"):
        return BASE_URL + "/" + src[3:]
    # h3/ 同级相对路径
    return BASE_URL + "/h3/" + src.lstrip("./")


def rewrite_h3_content_links(html: str) -> str:
    """将 content_html 中的 href=\"123.html\" 改为 href=\"/h3/123\"，使链接指向本应用详情页。"""
    return re.sub(
        r'href=(["\'])(\d+)\.html\1',
        r'href=\1/h3/\2\1',
        html,
    )


def parse_h3_page(html: str, page_id: int) -> dict:
    soup = BeautifulSoup(html, "lxml")

    title_tag = soup.find(["h1", "h2"])
    title = title_tag.get_text(strip=True) if title_tag else f"h3/{page_id}"

    # H3 资料页一般没有"更新时间"，尝试解析
    updated_at = None
    body_text = soup.get_text(" ", strip=True)
    m = re.search(r"更新于\s+([\d\-:\s]+)", body_text)
    if m:
        updated_at = m.group(1).strip()

    # ── 提取正文：只取 <article class="content"> 内部 ──
    article_tag = soup.find("article", class_="content")
    if article_tag:
        content_root = article_tag
    else:
        # 降级：尝试 <main> 或 <body>
        content_root = soup.find("main") or soup.body or soup

    # 移除非正文元素（保持标签完整性）
    for sel in ["#ajaxNews", "#artinfo", "#floatl", "script", "style"]:
        for tag in content_root.select(sel):
            tag.decompose()

    # 下载图片并替换 content_html 中的 src
    url_to_local: dict[str, str] = {}  # full_url -> local path
    index = 0
    for img_tag in content_root.find_all("img"):
        src = img_tag.get("src")
        if not src:
            continue
        full_url = resolve_h3_img_url(src, page_id)
        if full_url in url_to_local:
            # 已下载过，直接复用本地路径
            img_tag["src"] = url_to_local[full_url]
            continue
        local_rel = download_h3_image(page_id, full_url, index)
        index += 1
        if local_rel:
            local_path = "/" + local_rel
            url_to_local[full_url] = local_path
            img_tag["src"] = local_path

    # 输出 article 内部 HTML（不含 <article> 标签本身）
    content_html = content_root.decode_contents()
    # 将站内 .html 链接改为本应用详情页 /h3/{id}
    content_html = rewrite_h3_content_links(content_html)
    content_text = content_root.get_text("\n", strip=True)

    return {
        "page_id": page_id,
        "title": title,
        "updated_at": updated_at,
        "content_html": content_html,
        "content_text": content_text,
    }


def save_h3_page(category: str, name: str, data: dict) -> None:
    conn = get_db()
    cur = conn.cursor()
    url = H3_URL_TEMPLATE.format(page_id=data["page_id"])
    cur.execute(
        """
        INSERT INTO h3_pages (page_id, category, name, url, title, updated_at, content_html, content_text, modified_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(page_id) DO UPDATE SET
            category=excluded.category,
            name=excluded.name,
            url=excluded.url,
            title=excluded.title,
            updated_at=excluded.updated_at,
            content_html=excluded.content_html,
            content_text=excluded.content_text,
            modified_at=datetime('now')
        """,
        (
            data["page_id"],
            category,
            name,
            url,
            data["title"],
            data["updated_at"],
            data["content_html"],
            data["content_text"],
        ),
    )
    conn.commit()
    conn.close()


def scrape_h3_page(label: str, page_id: int) -> None:
    url = H3_URL_TEMPLATE.format(page_id=page_id)
    try:
        html = fetch(url)
    except Exception as e:
        print(f"  [!] 失败 {url}: {e}")
        return

    data = parse_h3_page(html, page_id)

    # label 格式："兵种-城堡"，拆为 category="兵种", name="城堡"
    parts = label.split("-", 1)
    category = parts[0] if len(parts) > 1 else ""
    name = parts[1] if len(parts) > 1 else label

    save_h3_page(category, name, data)
    print(f"  [OK] {label} => h3/{page_id}.html  标题: {data['title'][:40]}")


def scrape_all_h3() -> None:
    """一次性采集全部 H3 资料页（共 {len(H3_PAGES)} 个页面）"""
    init_db()
    init_h3_table()
    total = len(H3_PAGES)
    print(f"开始采集 H3 资料页，共 {total} 个页面…")
    for i, (label, page_id) in enumerate(H3_PAGES.items(), 1):
        print(f"[{i}/{total}] {label} (h3/{page_id}.html)")
        scrape_h3_page(label, page_id)
    print(f"H3 资料页采集完毕！共 {total} 个页面。")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="HeroWorld 全站采集脚本")
    parser.add_argument(
        "--all",
        action="store_true",
        help="采集现有的所有新闻详情页（默认 ID 1–1976）",
    )
    parser.add_argument(
        "--from-id",
        type=int,
        default=1,
        help="采集的最小 ID（包含），配合 --all 使用",
    )
    parser.add_argument(
        "--to-id",
        type=int,
        default=1976,
        help="采集的最大 ID（包含），配合 --all 使用",
    )
    parser.add_argument(
        "--h3",
        action="store_true",
        help="采集全部 H3 资料页（兵种、英雄、魔法、建筑、战役等）",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="以 10 秒轮询方式监控 page=1 最新详情",
    )

    args = parser.parse_args()

    if args.all:
        scrape_all_existing(max_id=args.to_id, min_id=args.from_id)

    if args.h3:
        scrape_all_h3()

    if args.watch:
        start_polling_in_background(10)
        # 简单阻塞主线程
        while True:
            time.sleep(3600)

