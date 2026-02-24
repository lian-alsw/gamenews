import axios from "axios";

// ───── 新闻文章 ─────

export interface ArticleSummary {
  id: number;
  title: string;
  updated_at?: string | null;
}

export interface ArticleDetail extends ArticleSummary {
  url: string;
  content_html: string;
  content_text: string;
}

export interface ArticleListResponse {
  total: number;
  page: number;
  page_size: number;
  items: ArticleSummary[];
}

// ───── H3 资料页 ─────

export interface H3Category {
  category: string;
  cnt: number;
}

export interface H3PageSummary {
  page_id: number;
  category: string;
  name: string;
  title: string;
  updated_at?: string | null;
}

export interface H3PageDetail extends H3PageSummary {
  url: string;
  content_html: string;
  content_text: string;
}

// ───── API Client ─────

const baseURL = import.meta.env.PROD ? "http://124.220.81.32" : "";
const client = axios.create({ baseURL });

// 新闻
export async function fetchArticles(params: {
  page?: number;
  page_size?: number;
  q?: string;
}): Promise<ArticleListResponse> {
  const res = await client.get<ArticleListResponse>("/api/articles", { params });
  return res.data;
}

export async function fetchArticleDetail(id: number): Promise<ArticleDetail> {
  const res = await client.get<ArticleDetail>(`/api/articles/${id}`);
  return res.data;
}

// H3
export async function fetchH3Categories(): Promise<H3Category[]> {
  const res = await client.get<H3Category[]>("/api/h3/categories");
  return res.data;
}

export async function fetchH3Pages(params?: {
  category?: string;
  q?: string;
}): Promise<H3PageSummary[]> {
  const res = await client.get<H3PageSummary[]>("/api/h3/pages", { params });
  return res.data;
}

export async function fetchH3PageDetail(pageId: number): Promise<H3PageDetail> {
  const res = await client.get<H3PageDetail>(`/api/h3/pages/${pageId}`);
  return res.data;
}
