export interface User {
  id: number;
  email: string;
  is_demo: boolean;
  csrf_token: string;
}

export interface Kpis {
  sales_count: number;
  gross_sales: number;
  fees: number;
  shipping: number;
  net_revenue: number;
  profit: number;
  profit_sales_count: number;
  avg_sale_price: number;
}

export interface Dashboard {
  kpis: Kpis;
  weekly: { week: string; net_revenue: number; sales_count: number }[];
  categories: { category: string; revenue: number; sales_count: number }[];
  top_items: { item_id: number; title: string; profit: number; units: number }[];
  price_bands: { band: string; sales_count: number; revenue: number }[];
  last_sale: string | null;
}

export interface Forecast {
  model: string | null;
  weeks: { week: string; value: number; low: number; high: number }[];
  reason?: string;
}

export interface Item {
  id: number;
  title: string;
  category: string;
  set_name: string | null;
  grade: string | null;
  cost_basis: number | null;
  units_sold: number;
  revenue: number;
}

export type Mapping = Record<string, string | null>;

export interface Preview {
  headers: string[];
  rows: Record<string, string>[];
  total_rows: number;
  suggested_mapping: Mapping;
  fields: { required: string[]; optional: string[] };
}

export interface ImportResult {
  total_rows: number;
  imported: number;
  duplicates: number;
  error_count: number;
  errors: { row: number; error: string; data: Record<string, string> }[];
}
