import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

// Fonts are bundled with the app (no Google Fonts request), with Cyrillic-ext for Kazakh letters.
import "@fontsource-variable/nunito";
import "@fontsource-variable/unbounded";

import { startAnalytics } from "./analytics";
import App from "./App";
import "./index.css";

startAnalytics();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
