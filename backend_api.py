import os
from typing import List, Optional

import sqlite3
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request

from backend_scraper import DB_PATH, H3_CATEGORY_ORDER, H3_PAGES, start_polling_in_background, init_db


app = FastAPI(title="HeroWorld News API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(__file__)
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
DATA_DIR = os.path.join(BASE_DIR, "data")

os.makedirs(STATIC_DIR, exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
# 挂载 data 目录，使 /data/h3_images/xxx.jpg 可被前端访问
app.mount("/data", StaticFiles(directory=DATA_DIR), name="data")
templates = Jinja2Templates(directory=TEMPLATE_DIR)


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    # 10 秒轮询首页，自动采集新文章
    start_polling_in_background(10)


@app.get("/api/articles")
def list_articles(
    q: Optional[str] = Query(None, description="关键词（标题或正文模糊匹配）"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
):
    offset = (page - 1) * page_size
    conn = get_db()
    cur = conn.cursor()

    conditions: List[str] = []
    params: List[object] = []

    if q:
        conditions.append("(title LIKE ? OR content_text LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like])

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    cur.execute(f"SELECT COUNT(*) as cnt FROM articles {where}", params)
    total = cur.fetchone()["cnt"]

    cur.execute(
        f"""
        SELECT id, title, updated_at
        FROM articles
        {where}
        ORDER BY id DESC
        LIMIT ? OFFSET ?
        """,
        (*params, page_size, offset),
    )
    rows = cur.fetchall()
    conn.close()

    items = [dict(row) for row in rows]
    return {"total": total, "page": page, "page_size": page_size, "items": items}


@app.get("/api/articles/{article_id}")
def get_article(article_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM articles WHERE id = ?", (article_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Article not found")

    article = dict(row)
    conn.close()
    return article


# ───── H3 资料页 API ─────


@app.get("/api/h3/categories")
def h3_categories():
    """返回 H3 全部分类及其页面数量，按原站左侧目录顺序"""
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "SELECT category, COUNT(*) as cnt FROM h3_pages GROUP BY category"
        )
        rows = cur.fetchall()
        conn.close()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"h3_categories error: {e!s}")
    by_cat = {(r["category"] if r["category"] is not None else ""): dict(r) for r in rows}
    ordered = []
    for cat in H3_CATEGORY_ORDER:
        if cat in by_cat:
            ordered.append(by_cat[cat])
    for cat, row in by_cat.items():
        if cat not in H3_CATEGORY_ORDER:
            ordered.append(row)
    return ordered


def _h3_category_rank(category: Optional[str]) -> int:
    if category is None:
        return len(H3_CATEGORY_ORDER)
    try:
        return H3_CATEGORY_ORDER.index(category)
    except ValueError:
        return len(H3_CATEGORY_ORDER)


@app.get("/api/h3/pages")
def h3_pages(
    category: Optional[str] = Query(None, description="按分类筛选"),
    q: Optional[str] = Query(None, description="搜索关键字"),
):
    """返回 H3 资料页列表，按原站目录顺序；可按分类或关键词筛选"""
    conn = get_db()
    cur = conn.cursor()
    conditions: List[str] = []
    params: List[object] = []

    if category:
        conditions.append("category = ?")
        params.append(category)
    if q:
        conditions.append("(title LIKE ? OR name LIKE ? OR content_text LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like, like])

    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    try:
        cur.execute(
            f"SELECT page_id, category, name, title, updated_at FROM h3_pages {where}",
            params,
        )
        rows = cur.fetchall()
        conn.close()
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=f"h3_pages query error: {e!s}")
    items = [dict(r) for r in rows]
    # 按原站顺序：先按分类顺序，同分类内按 H3_PAGES 中 (category, name) 顺序
    order_key: dict[tuple[str, str], int] = {}
    for i, (label, pid) in enumerate(H3_PAGES.items()):
        parts = label.split("-", 1)
        c = parts[0] if len(parts) > 1 else ""
        n = parts[1] if len(parts) > 1 else label
        order_key[(c, n)] = i
    def sort_key(r):
        cat = r.get("category") or ""
        name = r.get("name") or ""
        return (
            _h3_category_rank(cat if cat else None),
            order_key.get((cat, name), 999999),
        )
    items.sort(key=sort_key)
    return items


@app.get("/api/h3/pages/{page_id}")
def h3_page_detail(page_id: int):
    """返回单个 H3 资料页详情"""
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM h3_pages WHERE page_id = ?", (page_id,))
        row = cur.fetchone()
        if not row:
            conn.close()
            raise HTTPException(status_code=404, detail="H3 page not found")
        result = dict(row)
        conn.close()
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"h3_page_detail error: {e!s}")


@app.get("/", include_in_schema=False)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/article/{article_id}", include_in_schema=False)
async def article_page(article_id: int, request: Request):
    return templates.TemplateResponse(
        "article.html", {"request": request, "article_id": article_id}
    )

