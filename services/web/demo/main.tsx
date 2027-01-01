import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "../src/App";
import "../src/styles.css";
import { About } from "./About";
import "./demo.css";
import { answer } from "./server";

window.fetch = answer;

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App intro={<About />} />
  </StrictMode>,
);
