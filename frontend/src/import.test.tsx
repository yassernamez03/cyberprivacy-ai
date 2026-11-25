// @vitest-environment jsdom
import { test, expect, vi } from "vitest";
import { fireEvent, render } from "@testing-library/react";
import { Import } from "./import";
import { slice } from "./api";
test("paste unicode code points", () => {
  const load = vi.fn();
  const ui = render(
    <Import
      t={(en) => en}
      h={{ limit: 50000, pages: 50, size: 10485760 }}
      load={load}
    />,
  );
  fireEvent.click(ui.getByText("Paste text"));
  const value = "😀é été";
  fireEvent.change(ui.getByRole("textbox"), { target: { value } });
  fireEvent.click(ui.getByText("Import text"));
  expect(load).toHaveBeenCalledWith(value);
  expect(slice(value, 1, 3)).toBe("é");
});
