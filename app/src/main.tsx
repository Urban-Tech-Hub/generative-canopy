import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { loadConfig } from "./lib/data";
import { listenToUrl, syncUrl, useStore } from "./state/store";
import "./styles.css";

const root = createRoot(document.getElementById("root")!);

function fail(message: string) {
  root.render(
    <div className="fatal fatal--page" role="alert">
      <h1>
        Generative <span>Canopy</span>
      </h1>
      <p>{message}</p>
    </div>,
  );
}

if (!document.createElement("canvas").getContext("webgl2")) {
  fail("This tool needs WebGL 2, which this browser does not offer. Try a recent Chrome, Edge, Firefox or Safari.");
} else {
  loadConfig()
    .then((cfg) => {
      useStore.getState().init(cfg, window.location.hash);
      syncUrl();
      listenToUrl();
      root.render(
        <StrictMode>
          <App />
        </StrictMode>,
      );
    })
    .catch((e: Error) => {
      console.error(e);
      fail(`Could not load the tool's configuration (${e.message}).`);
    });
}
