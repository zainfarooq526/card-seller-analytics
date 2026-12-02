import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../api";
import { money } from "../format";
import type { Item } from "../types";

function Row({ item, readOnly, onListing }: { item: Item; readOnly: boolean; onListing: (item: Item) => void }) {
  const queryClient = useQueryClient();
  const [cost, setCost] = useState(item.cost_basis?.toFixed(2) ?? "");
  const [category, setCategory] = useState(item.category);
  const [error, setError] = useState("");

  async function save(body: Parameters<typeof api.updateItem>[1]) {
    setError("");
    try {
      await api.updateItem(item.id, body);
      // costs change profit, so the dashboard has to refetch too
      queryClient.invalidateQueries();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    }
  }

  function saveCost() {
    if (cost === (item.cost_basis?.toFixed(2) ?? "")) return;
    save(cost === "" ? { clear_cost_basis: true } : { cost_basis: cost });
  }

  function saveCategory() {
    if (category.trim() && category !== item.category) save({ category });
  }

  return (
    <tr>
      <td>
        {item.title}
        {error && <div className="error">{error}</div>}
      </td>
      <td>
        <input
          className="small"
          aria-label={"Category for " + item.title}
          value={category}
          disabled={readOnly}
          onChange={(e) => setCategory(e.target.value)}
          onBlur={saveCategory}
        />
      </td>
      <td>{item.grade ?? ""}</td>
      <td className="num">{item.units_sold}</td>
      <td className="num">{money(item.revenue)}</td>
      <td className="num">
        <input
          className="small num"
          aria-label={"Cost basis for " + item.title}
          type="number"
          min="0"
          step="0.01"
          placeholder="unknown"
          value={cost}
          disabled={readOnly}
          onChange={(e) => setCost(e.target.value)}
          onBlur={saveCost}
        />
      </td>
      <td>
        <button disabled={readOnly} onClick={() => onListing(item)}>
          Draft listing
        </button>
      </td>
    </tr>
  );
}

export default function InventoryPage({ readOnly }: { readOnly: boolean }) {
  const [q, setQ] = useState("");
  const [listing, setListing] = useState<{ title: string; description: string; source: string } | null>(null);
  const items = useQuery({ queryKey: ["items", q], queryFn: () => api.items(q) });

  async function draft(item: Item) {
    setListing(await api.listing(item.id));
  }

  return (
    <>
      <div className="row">
        <h1>Inventory</h1>
        <input placeholder="Search title or category" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>

      {listing && (
        <div className="card">
          <h2>Listing draft</h2>
          <p className="muted">
            {listing.source === "claude" ? "Written by Claude." : "Template text (no API key set)."} Edit it before you
            use it. Nothing is posted anywhere.
          </p>
          <label>
            Title ({listing.title.length}/80)
            <input maxLength={80} value={listing.title} onChange={(e) => setListing({ ...listing, title: e.target.value })} />
          </label>
          <label>
            Description
            <textarea
              rows={4}
              value={listing.description}
              onChange={(e) => setListing({ ...listing, description: e.target.value })}
            />
          </label>
          <button onClick={() => navigator.clipboard.writeText(listing.title + "\n\n" + listing.description)}>Copy</button>{" "}
          <button className="link" onClick={() => setListing(null)}>
            Close
          </button>
        </div>
      )}

      <div className="card">
        <p className="muted">
          {items.data ? items.data.total.toLocaleString() + " items. " : ""}
          Cost basis is what you paid for one card. Sales of items without one are left out of profit.
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Item</th>
                <th>Category</th>
                <th>Grade</th>
                <th className="num">Sold</th>
                <th className="num">Revenue</th>
                <th className="num">Cost basis</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {items.data?.items.map((item) => (
                <Row key={item.id} item={item} readOnly={readOnly} onListing={draft} />
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
