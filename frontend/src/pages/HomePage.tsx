import { useEffect, useState, useCallback } from "react";
import { Link } from "react-router-dom";
import {
  H3Category,
  H3PageSummary,
  fetchH3Categories,
  fetchH3Pages,
} from "../api";

const CATEGORY_ICONS: Record<string, string> = {
  兵种: "⚔️", 兵种附加: "🗡️", 英雄: "🦸", 英雄附加: "👑",
  魔法: "✨", 城镇建筑: "🏰", 建筑附加: "🏗️", 野外设施: "🗺️",
  指挥官: "🎖️", 光复战役: "📜", 末日战役: "🔥", 阴影战役: "🌑",
  追随神迹: "⭐", 历代记: "📖", BUG: "🐛", WOG其它: "🔧", 其它: "📁",
};

function LoadingDots() {
  return (
    <div className="flex items-center justify-center gap-1.5 py-16">
      <span className="loading-dot w-2.5 h-2.5 rounded-full bg-emerald-400" />
      <span className="loading-dot w-2.5 h-2.5 rounded-full bg-emerald-400" />
      <span className="loading-dot w-2.5 h-2.5 rounded-full bg-emerald-400" />
    </div>
  );
}

function HomePage() {
  const [h3Categories, setH3Categories] = useState<H3Category[]>([]);
  const [h3SelectedCat, setH3SelectedCat] = useState<string | null>(null);
  const [h3Pages, setH3Pages] = useState<H3PageSummary[]>([]);
  const [h3Loading, setH3Loading] = useState(false);
  const [h3Search, setH3Search] = useState("");

  const loadH3 = useCallback(async () => {
    setH3Loading(true);
    try {
      const [cats, pages] = await Promise.all([
        fetchH3Categories(),
        fetchH3Pages({ category: h3SelectedCat || undefined, q: h3Search.trim() || undefined }),
      ]);
      setH3Categories(cats);
      setH3Pages(pages);
    } catch (e) { console.error(e); }
    finally { setH3Loading(false); }
  }, [h3SelectedCat, h3Search]);

  useEffect(() => { loadH3(); }, [h3SelectedCat]); // eslint-disable-line

  const h3Grouped = h3Pages.reduce<Record<string, H3PageSummary[]>>((acc, p) => {
    (acc[p.category] ??= []).push(p); return acc;
  }, {});

  const h3TotalCount = h3Categories.reduce((s, c) => s + c.cnt, 0);

  return (
    <div className="max-w-6xl mx-auto px-3 py-4 sm:px-4 md:py-6">
      {/* 顶部：移动端紧凑 */}
      <header className="mb-4 sm:mb-6">
        <div className="header-bar rounded-lg sm:rounded-xl p-3 sm:p-4 md:p-5 text-white flex items-center justify-between">
          <div className="min-w-0">
            <h1 className="text-lg sm:text-xl md:text-2xl font-bold tracking-wide truncate">
              HEROWORLD
            </h1>
            <p className="text-[11px] sm:text-xs text-white/90 mt-0.5 tracking-wider">
              英雄世界数据中心
            </p>
          </div>
          <span className="hidden sm:inline-flex text-xs px-2.5 py-1 rounded-full bg-white/15 text-white/90 font-medium shrink-0 ml-2">
            ● 实时同步
          </span>
        </div>
      </header>

      {/* H3 资料库 */}
      <div>
          {/* 搜索 + 统计：移动端上下堆叠、输入全宽 */}
          <div className="card rounded-lg sm:rounded-xl p-3 mb-3 sm:mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2 text-xs sm:text-sm text-gray-500 shrink-0">
              <span className="inline-block w-1.5 h-1.5 sm:w-2 sm:h-2 rounded-full bg-emerald-500" />
              共 <strong className="text-gray-800">{h3TotalCount}</strong> 条 · <strong className="text-gray-800">{h3Categories.length}</strong> 分类
            </div>
            <div className="flex gap-2 w-full sm:w-auto">
              <input
                value={h3Search}
                onChange={(e) => setH3Search(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter") loadH3(); }}
                type="search"
                placeholder="搜索资料…"
                className="input-clean rounded-lg py-2.5 sm:py-1.5 px-3 text-sm flex-1 min-w-0 sm:w-48"
              />
              <button onClick={loadH3} className="btn-primary rounded-lg px-4 py-2.5 sm:py-1.5 text-sm shrink-0 min-h-[44px] sm:min-h-0">
                搜索
              </button>
            </div>
          </div>

          {/* 分类标签：移动端小间距、易点 */}
          <div className="flex flex-wrap gap-1.5 sm:gap-2 mb-4 sm:mb-5">
            <button
              className={`cat-chip ${h3SelectedCat === null ? "active" : ""}`}
              onClick={() => setH3SelectedCat(null)}
            >
              全部
            </button>
            {h3Categories.map((cat) => (
              <button
                key={cat.category}
                className={`cat-chip ${h3SelectedCat === cat.category ? "active" : ""}`}
                onClick={() => setH3SelectedCat(h3SelectedCat === cat.category ? null : cat.category)}
              >
                {CATEGORY_ICONS[cat.category] || "📄"} {cat.category}
                <span className="ml-1 text-gray-400">({cat.cnt})</span>
              </button>
            ))}
          </div>

          {/* 内容列表 */}
          {h3Loading ? <LoadingDots /> : h3Pages.length === 0 ? (
            <div className="card rounded-lg sm:rounded-xl p-8 sm:p-10 text-center text-sm text-gray-400">暂无数据</div>
          ) : (
            <div className="space-y-4 sm:space-y-6">
              {Object.entries(h3Grouped).map(([cat, pages]) => (
                <section key={cat}>
                  <div className="flex items-center gap-2 mb-2 sm:mb-3">
                    <span className="text-sm sm:text-base">{CATEGORY_ICONS[cat] || "📄"}</span>
                    <h3 className="text-xs sm:text-sm font-semibold text-gray-700">{cat}</h3>
                    <span className="text-[10px] sm:text-xs text-gray-400">({pages.length})</span>
                    <div className="flex-1 divider" />
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-2 sm:gap-2.5">
                    {pages.map((p) => (
                      <Link
                        key={p.page_id}
                        to={`/h3/${p.page_id}`}
                        className="card rounded-lg sm:rounded-xl p-2.5 sm:p-3 flex flex-col gap-0.5 sm:gap-1 group min-h-[72px] sm:min-h-0"
                      >
                        <span className="text-xs sm:text-sm font-medium text-gray-700 group-hover:text-emerald-700 transition-colors line-clamp-2">
                          {p.name || p.title}
                        </span>
                        <span className="text-[10px] sm:text-[11px] text-gray-400 line-clamp-1">{p.title}</span>
                      </Link>
                    ))}
                  </div>
                </section>
              ))}
            </div>
          )}
      </div>
    </div>
  );
}

export default HomePage;
