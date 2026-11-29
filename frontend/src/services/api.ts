export async function request<T>(path: string, token?: string, body?: object, method = "POST"): Promise<T> {
  const response = await fetch("/api" + path, {
    method: body ? method : "GET",
    headers: {
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(body && !(body instanceof FormData) ? { "Content-Type": "application/json" } : {}),
    },
    body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const result = await response.json().catch(() => null);
    const detail = result?.detail;
    throw new Error(typeof detail === "string" ? detail : "Request failed (" + response.status + "). Check the form and try again.");
  }
  return response.json();
}

export async function downloadDocument(path: string, token: string, filename: string) {
  const response = await fetch("/api" + path, { headers: { Authorization: "Bearer " + token } });
  if (!response.ok) throw new Error("Unable to download document");
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
