import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArticleDetail, fetchArticleDetail } from "../api";

function LoadingDots() {
  return (
    <div className="flex items-center justify-center gap-1.5 py-16">
      <span className="loading-dot w-2.5 h-2.5 rounded-full bg-emerald-400" />
      <span className="loading-dot w-2.5 h-2.5 rounded-full bg-emerald-400" />
      <span className="loading-dot w-2.5 h-2.5 rounded-full bg-emerald-400" />
    </div>
  );
}

function ArticlePage() {
  const params = useParams<{ id: string }>();
  const articleId = Number(params.id);
  const [article, setArticle] = useState<ArticleDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const contentRef = useRef<HTMLElement>(null);

  // 表格自动包裹 overflow wrapper
  useEffect(() => {
    if (!contentRef.current) return;
    contentRef.current.querySelectorAll("table").forEach((table) => {
      if (table.parentElement?.classList.contains("table-wrapper")) return;
      const wrapper = document.createElement("div");
      wrapper.className = "table-wrapper";
      table.parentNode?.insertBefore(wrapper, table);
      wrapper.appendChild(table);
    });
  }, [article]);

  // 显示/隐藏：为“显示/隐藏 xxx”链接绑定点击切换（原文用 jQuery，我们自实现）
  useEffect(() => {
    const root = contentRef.current;
    if (!root || !article) return;
    const links = root.querySelectorAll<HTMLAnchorElement>('a[onclick*="toggleClass"], a[onclick*="hidden"]');
    const handlers: Array<{ link: HTMLAnchorElement; fn: () => void }> = [];
    links.forEach((link) => {
      const onclick = link.getAttribute("onclick") || "";
      const idMatch = onclick.match(/#([a-zA-Z0-9_]+)/);
      if (!idMatch) return;
      const id = idMatch[1];
      const fn = (e: Event) => {
        e.preventDefault();
        const el = root.querySelector(`#${id}`);
        if (el) el.classList.toggle("hidden");
      };
      link.addEventListener("click", fn);
      link.classList.add("toggle-show-hide");
      handlers.push({ link, fn });
    });
    return () => {
      handlers.forEach(({ link, fn }) => {
        link.removeEventListener("click", fn);
        link.classList.remove("toggle-show-hide");
      });
    };
  }, [article]);

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        if (!Number.isFinite(articleId)) return;
        const data = await fetchArticleDetail(articleId);
        setArticle(data);
      } catch (e) {
        console.error(e);
        setArticle(null);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [articleId]);

  return (
    <div className="max-w-4xl mx-auto px-3 py-4 sm:px-4 md:py-6 overflow-x-hidden">
      <header className="flex items-center justify-between gap-2 mb-4 sm:mb-5">
        <Link to="/" className="btn-outline rounded-lg px-3 py-2.5 sm:py-1.5 text-xs flex items-center gap-1 min-h-[44px] sm:min-h-0 shrink-0">
          <svg className="w-3.5 h-3.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path d="M15 19l-7-7 7-7" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          返回列表
        </Link>
        <span className="text-[10px] sm:text-xs text-gray-400 shrink-0">NEWS #{articleId}</span>
      </header>

      <main className="card rounded-xl sm:rounded-2xl p-4 sm:p-5 md:p-8">
        {loading && <LoadingDots />}

        {!loading && !article && (
          <div className="text-center py-16">
            <p className="text-gray-400">未找到该文章</p>
          </div>
        )}

        {!loading && article && (
          <article className="min-w-0">
            <h1 className="text-base sm:text-xl md:text-2xl font-bold text-gray-900 mb-2 sm:mb-3 leading-tight break-words">
              {article.title || `文章 #${articleId}`}
            </h1>

            <div className="flex flex-wrap items-center gap-2 sm:gap-3 text-[11px] sm:text-xs text-gray-400 mb-4 sm:mb-5">
              {article.updated_at && (
                <span className="flex items-center gap-1.5">
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <circle cx="12" cy="12" r="10" strokeWidth="2" />
                    <path d="M12 6v6l4 2" strokeWidth="2" strokeLinecap="round" />
                  </svg>
                  {article.updated_at}
                </span>
              )}
              {article.url && (
                <a
                  href={article.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-1 text-emerald-600 hover:text-emerald-700 transition-colors"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                    <path d="M15 3h6v6" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                    <path d="M10 14L21 3" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                  查看原文
                </a>
              )}
            </div>

            <div className="divider mb-4 sm:mb-5" />

            <section className="content overflow-x-hidden" ref={contentRef}>
              <div dangerouslySetInnerHTML={{ __html: article.content_html }} />
            </section>
          </article>
        )}
      </main>
    </div>
  );
}

export default ArticlePage;
