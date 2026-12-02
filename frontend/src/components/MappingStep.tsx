import type { Mapping, Preview } from "../types";

const LABELS: Record<string, string> = {
  title: "Item title",
  sold_at: "Sold date",
  sale_price: "Sale price (line total)",
  quantity: "Quantity",
  platform_fee: "Platform fee",
  shipping_cost: "Shipping cost",
  cost: "What you paid (line total)",
};

interface Props {
  preview: Preview;
  mapping: Mapping;
  onChange: (mapping: Mapping) => void;
  onImport: () => void;
  busy?: boolean;
}

export default function MappingStep({ preview, mapping, onChange, onImport, busy }: Props) {
  const fields = [...preview.fields.required, ...preview.fields.optional];
  const missing = preview.fields.required.filter((f) => !mapping[f]);
  const mapped = new Set(Object.values(mapping).filter(Boolean));
  const ignored = preview.headers.filter((h) => !mapped.has(h));

  return (
    <div className="card">
      <h2>Match your columns</h2>
      <p className="muted">
        {preview.total_rows.toLocaleString()} rows found. Columns you don't match are ignored and never stored.
      </p>
      <div className="mapping">
        {fields.map((field) => (
          <label key={field}>
            {LABELS[field] ?? field}
            {preview.fields.required.includes(field) && <span className="req"> *</span>}
            <select
              aria-label={LABELS[field] ?? field}
              value={mapping[field] ?? ""}
              onChange={(e) => onChange({ ...mapping, [field]: e.target.value || null })}
            >
              <option value="">(not in my file)</option>
              {preview.headers.map((h) => (
                <option key={h} value={h}>
                  {h}
                </option>
              ))}
            </select>
          </label>
        ))}
      </div>
      {ignored.length > 0 && <p className="muted">Ignored: {ignored.join(", ")}</p>}
      {missing.length > 0 && <p className="error">Still needed: {missing.map((f) => LABELS[f]).join(", ")}</p>}
      <button className="primary" disabled={missing.length > 0 || busy} onClick={onImport}>
        {busy ? "Importing…" : `Import ${preview.total_rows.toLocaleString()} rows`}
      </button>

      <h3>First {preview.rows.length} rows</h3>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {preview.headers.map((h) => (
                <th key={h} className={mapped.has(h) ? "" : "ignored"}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {preview.rows.map((row, i) => (
              <tr key={i}>
                {preview.headers.map((h) => (
                  <td key={h} className={mapped.has(h) ? "" : "ignored"}>
                    {row[h]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
