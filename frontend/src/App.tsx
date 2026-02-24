import { Routes, Route, Navigate } from "react-router-dom";
import HomePage from "./pages/HomePage";
import ArticlePage from "./pages/ArticlePage";
import H3Page from "./pages/H3Page";
import Lightbox from "./components/Lightbox";

function App() {
  return (
    <>
      <Lightbox />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/article/:id" element={<ArticlePage />} />
        <Route path="/h3/:pageId" element={<H3Page />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}

export default App;
