import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App";

const rootElement = document.getElementById("root");
if (!rootElement) {
  throw new Error("Root elem nem található! Ellenőrizd az index.html fájlt.");
}

createRoot(rootElement).render(
  <StrictMode>
    <App />
  </StrictMode>
);
