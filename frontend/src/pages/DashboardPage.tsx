import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api";
import KpiCards from "../components/KpiCards";
import { money, shortDate } from "../format";

const RANGES: { label: string; days: number | null }[] = [
  { label: "Last 30 days", days: 30 },
  { label: "Last 90 days", days: 90 },
  { label: "Last 12 months", days: 365 },
  { label: "All time", days: null },
];
const BLUE = "#2f6fed";
const ORANGE = "#e8833a";
const dollars = (v: number) => (v >= 1000 ? "$" + Math.round(v / 1000) + "k" : "$" + v);

function tooltipValue(v: unknown) {
  if (Array.isArray(v)) return v.map((x) => money(Number(x))).join(" to ");
  return money(Number(v));
}

export default function DashboardPage() {
  const [days, setDays] = useState<number | null>(365);
  // ranges count back from the most recent sale, not from today, so old data still shows something
  const all = useQuery({ queryKey: ["dashboard", null], queryFn: () => api.dashboard(null, null) });
  const lastSale = all.data?.last_sale ?? null;
  const ranged = useQuery({
    queryKey: ["dashboard", days],
    queryFn: () => api.dashboard(days, lastSale),
    enabled: days !== null && lastSale !== null,
  });
  const forecast = useQuery({ queryKey: ["forecast"], queryFn: api.forecast });
  const summary = useQuery({ queryKey: ["summary"], queryFn: api.summary });

  const data = days === null ? all.data : ranged.data;
  if (all.isError) return <p className="error">Could not load the dashboard.</p>;
  if (!all.data) return <p className="center">Loading…</p>;
  if (all.data.kpis.sales_count === 0) {
    return <p className="card center">No sales yet. Go to Import and upload a CSV of your orders.</p>;
  }
  if (!data) return <p className="center">Loading…</p>;

  const weekly = [
    ...data.weekly.map((w) => ({ week: w.week, net: w.net_revenue })),
    ...(forecast.data?.weeks ?? []).map((w) => ({ week: w.week, forecast: w.value, band: [w.low, w.high] })),
  ];

  return (
    <>
      <div className="row">
        <h1>Dashboard</h1>
        <select aria-label="Date range" value={days ?? "all"} onChange={(e) => setDays(Number(e.target.value) || null)}>
          {RANGES.map((r) => (
            <option key={r.label} value={r.days ?? "all"}>
              {r.label}
            </option>
          ))}
        </select>
      </div>

      <KpiCards kpis={data.kpis} />

      {summary.data && summary.data.bullets.length > 0 && (
        <section className="card">
          <h2>Last 4 weeks</h2>
          <ul>
            {summary.data.bullets.map((b) => (
              <li key={b}>{b}</li>
            ))}
          </ul>
        </section>
      )}

      <section className="card">
        <h2>Weekly net revenue</h2>
        {forecast.data?.model && (
          <p className="muted">
            Orange is the forecast for the next {forecast.data.weeks.length} weeks ({forecast.data.model} model) with its
            80% range.
          </p>
        )}
        <ResponsiveContainer width="100%" height={300}>
          <ComposedChart data={weekly}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="week" tickFormatter={shortDate} minTickGap={40} />
            <YAxis tickFormatter={dollars} width={50} />
            <Tooltip formatter={tooltipValue} labelFormatter={(l) => "Week of " + shortDate(String(l))} />
            <Area isAnimationActive={false} dataKey="band" name="Forecast range" stroke="none" fill={ORANGE} fillOpacity={0.2} />
            <Line isAnimationActive={false} dataKey="net" name="Net revenue" stroke={BLUE} dot={false} strokeWidth={2} />
            <Line isAnimationActive={false} dataKey="forecast" name="Forecast" stroke={ORANGE} dot={false} strokeWidth={2} strokeDasharray="5 4" />
          </ComposedChart>
        </ResponsiveContainer>
      </section>

      <div className="grid2">
        <section className="card">
          <h2>Revenue by category</h2>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={data.categories} layout="vertical">
              <XAxis type="number" tickFormatter={dollars} />
              <YAxis type="category" dataKey="category" width={90} />
              <Tooltip formatter={tooltipValue} />
              <Bar isAnimationActive={false} dataKey="revenue" name="Revenue" fill={BLUE} />
            </BarChart>
          </ResponsiveContainer>
        </section>

        <section className="card">
          <h2>Sales by price band</h2>
          <p className="muted">Number of sales by price per card.</p>
          <ResponsiveContainer width="100%" height={230}>
            <BarChart data={data.price_bands}>
              <XAxis dataKey="band" interval={0} tick={{ fontSize: 11 }} />
              <YAxis width={40} />
              <Tooltip />
              <Bar isAnimationActive={false} dataKey="sales_count" name="Sales" fill={BLUE} />
            </BarChart>
          </ResponsiveContainer>
        </section>
      </div>

      <section className="card">
        <h2>Top 10 items by profit</h2>
        <p className="muted">Only items with a cost basis. Add costs on the Inventory page.</p>
        <table>
          <thead>
            <tr>
              <th>Item</th>
              <th className="num">Units</th>
              <th className="num">Profit</th>
            </tr>
          </thead>
          <tbody>
            {data.top_items.map((t) => (
              <tr key={t.item_id}>
                <td>{t.title}</td>
                <td className="num">{t.units}</td>
                <td className="num">{money(t.profit)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
