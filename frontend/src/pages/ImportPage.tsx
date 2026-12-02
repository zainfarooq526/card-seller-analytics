import { useState } from "react";
import { api } from "../api";
import MappingStep from "../components/MappingStep";
import type { ImportResult, Mapping, Preview } from "../types";

interface Props {
  readOnly: boolean;
  onImported: () => void;
}

function downloadErrors(result: ImportResult) {
  const columns = Object.keys(result.errors[0].data);
  const quote = (v: unknown) => '"' + String(v ?? "").replace(/"/g, '""') + '"';
  const lines = [
    ["row", "error", ...columns].map(quote).join(","),
    ...result.errors.map((e) => [e.row, e.error, ...columns.map((c) => e.data[c])].map(quote).join(",")),
  ];
  const url = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "import-errors.csv";
  a.click();
  URL.revokeObjectURL(url);
}

export default function ImportPage({ readOnly, onImported }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [mapping, setMapping] = useState<Mapping>({});
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function choose(chosen: File | undefined) {
    if (!chosen) return;
    setError("");
    setResult(null);
    try {
      const p = await api.preview(chosen);
      setFile(chosen);
      setPreview(p);
      setMapping(p.suggested_mapping);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not read that file");
    }
  }

  async function runImport() {
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      setResult(await api.runImport(file, mapping));
      setPreview(null);
      onImported();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Import orders</h1>
      <div className="card">
        <p>
          Upload a CSV export of your orders. Buyer names, usernames and addresses are never stored. Uploading the same
          file twice does not create duplicates.
        </p>
        <input
          type="file"
          accept=".csv,text/csv"
          aria-label="CSV file"
          disabled={readOnly}
          onChange={(e) => choose(e.target.files?.[0])}
        />
        {readOnly && <p className="muted">Uploading is turned off in the demo.</p>}
        {error && <p className="error">{error}</p>}
      </div>

      {preview && (
        <MappingStep preview={preview} mapping={mapping} onChange={setMapping} onImport={runImport} busy={busy} />
      )}

      {result && (
        <div className="card">
          <h2>Import finished</h2>
          <p data-testid="import-result">
            {result.imported.toLocaleString()} imported, {result.duplicates.toLocaleString()} already there,{" "}
            {result.error_count.toLocaleString()} with errors.
          </p>
          {result.errors.length > 0 && (
            <>
              <button onClick={() => downloadErrors(result)}>Download rows with errors</button>
              <table>
                <thead>
                  <tr>
                    <th>Row</th>
                    <th>Problem</th>
                  </tr>
                </thead>
                <tbody>
                  {result.errors.slice(0, 20).map((e) => (
                    <tr key={e.row}>
                      <td>{e.row}</td>
                      <td>{e.error}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      )}
    </>
  );
}
