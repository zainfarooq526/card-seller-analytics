import { money } from "../format";
import type { Kpis } from "../types";

export default function KpiCards({ kpis }: { kpis: Kpis }) {
  const cards = [
    { label: "Gross sales", value: money(kpis.gross_sales) },
    { label: "Fees", value: money(kpis.fees) },
    { label: "Shipping", value: money(kpis.shipping) },
    { label: "Net revenue", value: money(kpis.net_revenue) },
    {
      label: "Profit",
      value: money(kpis.profit),
      // profit only exists for sales where we know what the card cost
      note: `from ${kpis.profit_sales_count.toLocaleString()} of ${kpis.sales_count.toLocaleString()} sales with a known cost`,
    },
    { label: "Sales", value: kpis.sales_count.toLocaleString() },
    { label: "Avg. sale price", value: money(kpis.avg_sale_price) },
  ];
  return (
    <section className="kpis">
      {cards.map((c) => (
        <div className="card kpi" key={c.label}>
          <div className="label">{c.label}</div>
          <div className="value">{c.value}</div>
          {c.note && <div className="note">{c.note}</div>}
        </div>
      ))}
    </section>
  );
}
