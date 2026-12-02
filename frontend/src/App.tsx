import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, DEMO } from "./api";
import DashboardPage from "./pages/DashboardPage";
import ImportPage from "./pages/ImportPage";
import InventoryPage from "./pages/InventoryPage";
import LoginPage from "./pages/LoginPage";

type Page = "dashboard" | "import" | "inventory";
const PAGES: { id: Page; label: string }[] = [
  { id: "dashboard", label: "Dashboard" },
  { id: "import", label: "Import" },
  { id: "inventory", label: "Inventory" },
];

export default function App() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState<Page>("dashboard");
  const me = useQuery({ queryKey: ["me"], queryFn: api.me });

  if (me.isLoading) return <p className="center">Loading…</p>;
  if (!me.data) return <LoginPage onDone={() => queryClient.invalidateQueries({ queryKey: ["me"] })} />;

  const readOnly = DEMO || me.data.is_demo;

  async function logout() {
    await api.logout();
    // reload so nothing from the old session is left in memory
    window.location.reload();
  }

  return (
    <>
      <header className="topbar">
        <strong>Card Seller Analytics</strong>
        <nav>
          {PAGES.map((p) => (
            <button key={p.id} className={page === p.id ? "tab active" : "tab"} onClick={() => setPage(p.id)}>
              {p.label}
            </button>
          ))}
        </nav>
        <span className="who">
          {me.data.email}
          {!DEMO && (
            <button className="link" onClick={logout}>
              Log out
            </button>
          )}
        </span>
      </header>
      {readOnly && (
        <div className="banner">
          Read-only demo on synthetic data. Nothing here is a real sale. Importing and editing are turned off.
        </div>
      )}
      <main>
        {page === "dashboard" && <DashboardPage />}
        {page === "import" && <ImportPage readOnly={readOnly} onImported={() => queryClient.invalidateQueries()} />}
        {page === "inventory" && <InventoryPage readOnly={readOnly} />}
      </main>
    </>
  );
}
