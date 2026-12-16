/** An Exit as the API sends it. The price fields exist only in what staff receive: a clerk's rows have none. */
export interface Exit {
  id: number;
  version: number;
  buyer_id: number;
  buyer_name: string;
  seller_id: number;
  seller_name: string;
  potato_type_id: number;
  potato_type_name: string;
  weight: number;
  sacks_count: number;
  chamber_number: number;
  date: string;
  notes: string | null;
  review_status: string;
  created_by?: number | null;
  price_per_unit?: string | number | null;
  total_price?: string | number | null;
}
