import { useEffect, useState, useCallback } from "react";

/**
 * 全局图片预览 Lightbox —— 监听 .content 区域内的 img 点击
 */
export default function Lightbox() {
  const [src, setSrc] = useState<string | null>(null);

  const handleClick = useCallback((e: MouseEvent) => {
    const target = e.target as HTMLElement;
    if (target.tagName === "IMG" && target.closest(".content")) {
      const imgSrc = (target as HTMLImageElement).src;
      if (imgSrc) {
        e.preventDefault();
        e.stopPropagation();
        setSrc(imgSrc);
      }
    }
  }, []);

  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    if (e.key === "Escape") setSrc(null);
  }, []);

  useEffect(() => {
    document.addEventListener("click", handleClick);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("click", handleClick);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [handleClick, handleKeyDown]);

  if (!src) return null;

  return (
    <div className="lightbox-overlay" onClick={() => setSrc(null)}>
      <img
        src={src}
        alt="预览"
        onClick={(e) => e.stopPropagation()}
      />
    </div>
  );
}
