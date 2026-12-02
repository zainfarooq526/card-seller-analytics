import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import type { Mapping, Preview } from "../types";
import MappingStep from "./MappingStep";

const preview: Preview = {
  headers: ["Product", "When", "Buyer", "Total"],
  rows: [{ Product: "Pokemon Pikachu Rare", When: "2026-01-05", Buyer: "someone", Total: "12.00" }],
  total_rows: 1,
  suggested_mapping: { title: "Product", sold_at: null, sale_price: "Total", quantity: null },
  fields: { required: ["title", "sold_at", "sale_price"], optional: ["quantity"] },
};

function Harness({ onImport }: { onImport: (m: Mapping) => void }) {
  const [mapping, setMapping] = useState<Mapping>(preview.suggested_mapping);
  return <MappingStep preview={preview} mapping={mapping} onChange={setMapping} onImport={() => onImport(mapping)} />;
}

test("starts from the suggested mapping", () => {
  render(<Harness onImport={() => {}} />);
  expect(screen.getByLabelText("Item title")).toHaveValue("Product");
  expect(screen.getByLabelText("Sale price (line total)")).toHaveValue("Total");
  expect(screen.getByLabelText("Sold date")).toHaveValue("");
});

test("import is blocked until every required field has a column", async () => {
  const onImport = vi.fn();
  render(<Harness onImport={onImport} />);

  const button = screen.getByRole("button", { name: "Import 1 rows" });
  expect(button).toBeDisabled();
  expect(screen.getByText("Still needed: Sold date")).toBeInTheDocument();

  await userEvent.selectOptions(screen.getByLabelText("Sold date"), "When");
  expect(button).toBeEnabled();
  await userEvent.click(button);
  expect(onImport).toHaveBeenCalledWith({ title: "Product", sold_at: "When", sale_price: "Total", quantity: null });
});

test("unmapped columns such as the buyer are listed as ignored", () => {
  render(<Harness onImport={() => {}} />);
  expect(screen.getByText("Ignored: When, Buyer")).toBeInTheDocument();
});
