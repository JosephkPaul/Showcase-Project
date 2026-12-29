import { render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "./App";

afterEach(() => vi.unstubAllGlobals());

test("shows which service is not reachable", async () => {
  vi.stubGlobal("fetch", async (url: string) => new Response(null, { status: url.includes("agents") ? 503 : 200 }));

  render(<App />);

  expect(await screen.findByText("Running")).toBeTruthy();
  expect(await screen.findByText("Not reachable")).toBeTruthy();
});
