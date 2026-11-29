import { useEffect, useState } from "react";
import { request } from "../services/api";

export function useApiData<T>(path: string, token: string) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");

  async function reload() {
    setData(await request<T>(path, token));
  }

  useEffect(() => {
    let active = true;
    setData(undefined);
    setError("");
    request<T>(path, token).then(result => {
      if (active) setData(result);
    }).catch(problem => {
      if (active) setError(problem.message);
    });
    return () => { active = false; };
  }, [path, token]);

  return { data, error, reload };
}
