import { render, screen } from "@testing-library/react";
import KpiCards from "./KpiCards";

const kpis = {
  sales_count: 6,
  gross_sales: 316,
  fees: 35.55,
  shipping: 5,
  net_revenue: 275.45,
  profit: 90.9,
  profit_sales_count: 4,
  avg_sale_price: 52.67,
};

test("shows every KPI formatted as money", () => {
  render(<KpiCards kpis={kpis} />);
  expect(screen.getByText("Gross sales").nextSibling).toHaveTextContent("$316.00");
  expect(screen.getByText("Fees").nextSibling).toHaveTextContent("$35.55");
  expect(screen.getByText("Net revenue").nextSibling).toHaveTextContent("$275.45");
  expect(screen.getByText("Avg. sale price").nextSibling).toHaveTextContent("$52.67");
  expect(screen.getByText("Sales").nextSibling).toHaveTextContent("6");
});

test("says how many sales the profit number is based on", () => {
  render(<KpiCards kpis={kpis} />);
  expect(screen.getByText("$90.90")).toBeInTheDocument();
  expect(screen.getByText("from 4 of 6 sales with a known cost")).toBeInTheDocument();
});

test("large amounts drop the cents", () => {
  render(<KpiCards kpis={{ ...kpis, gross_sales: 598805.52 }} />);
  expect(screen.getByText("$598,806")).toBeInTheDocument();
});
