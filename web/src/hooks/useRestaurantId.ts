import { useEffect, useState } from "react";
import { api } from "../lib/api";

const STORAGE_KEY = "restauro_restaurant_id";

let _cached: number | null =
  parseInt(localStorage.getItem(STORAGE_KEY) ?? "", 10) || null;

export function useRestaurantId(): number {
  const [rid, setRid] = useState<number>(_cached ?? 0);

  useEffect(() => {
    if (_cached) return;
    api
      .get<{ restaurants: { id: number }[] }>("/api/restaurants")
      .then((res) => {
        const id = res.data.restaurants[0]?.id ?? 1;
        _cached = id;
        localStorage.setItem(STORAGE_KEY, String(id));
        setRid(id);
      })
      .catch(() => setRid(1));
  }, []);

  return rid || 1;
}
