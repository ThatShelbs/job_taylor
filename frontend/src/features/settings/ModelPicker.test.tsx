import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeAll, expect, test } from "vitest";
import { ModelPicker } from "./ModelPicker";

beforeAll(() => {
  // Radix Select needs these; jsdom lacks them.
  Element.prototype.hasPointerCapture ??= () => false;
  Element.prototype.scrollIntoView ??= () => {};
});

function Harness({ start }: { start: string }) {
  const [model, setModel] = useState(start);
  return (
    <>
      <ModelPicker value={model} onChange={setModel} />
      <output>{model}</output>
    </>
  );
}

async function pick(name: string) {
  await userEvent.click(screen.getByRole("combobox", { name: "Model" }));
  await userEvent.click(await screen.findByRole("option", { name }));
}

test("a custom model id can be chosen and typed, even one that starts like a listed name", async () => {
  render(<Harness start="opus" />);
  expect(screen.queryByLabelText("Custom model id")).toBeNull();
  await pick("Custom model id");
  const input = screen.getByLabelText("Custom model id");
  await userEvent.type(input, "opus");
  expect(input).toBeInTheDocument();
  await userEvent.clear(input);
  await userEvent.type(input, " claude-opus-5-6 ");
  expect(screen.getByRole("status")).toHaveTextContent(/^claude-opus-5-6$/);
});

test("a saved custom id shows its box, and picking a listed name leaves it", async () => {
  render(<Harness start="claude-sonnet-5-6" />);
  expect(screen.getByLabelText("Custom model id")).toHaveValue("claude-sonnet-5-6");
  await pick("sonnet");
  expect(screen.queryByLabelText("Custom model id")).toBeNull();
  expect(screen.getByRole("status")).toHaveTextContent(/^sonnet$/);
});
