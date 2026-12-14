export class RequestError extends Error { constructor(message: string, public status: number) { super(message); } }
export async function api<T = any>(path: string, method = "GET", data?: unknown): Promise<T> {
  let response: Response;
  try { response = await fetch(path.replace("/api/catalog", "/manager/catalog/api"), { method: method === "GET" ? "GET" : "POST", credentials: "same-origin", cache: "no-store", headers: { "X-Lusar-Action": method, ...(data instanceof FormData ? {} : { "Content-Type": "application/json" }) }, body: data === undefined ? undefined : data instanceof FormData ? data : JSON.stringify(data) }); }
  catch { throw new RequestError("Нет связи. Правки остаются в форме. Проверьте подключение и повторите сохранение.", 0); }
  const result = await response.json().catch(() => ({})) as T & { error?: string };
  if (!response.ok) throw new RequestError(result.error || "Не удалось выполнить действие. Повторите попытку.", response.status);
  return result;
}
export function download(blob: Blob, filename: string) { const url = URL.createObjectURL(blob); const a = document.createElement("a"); a.href = url; a.download = filename; a.click(); setTimeout(() => URL.revokeObjectURL(url), 2000); }
export async function optimizePhoto(file: File): Promise<File> {
  if (!/image\/(jpeg|png|webp)/.test(file.type)) throw new Error("Выберите JPG, PNG или WebP. HEIC нужно сначала экспортировать в JPG.");
  if (file.size > 10 * 1024 * 1024) throw new Error("Размер фото не должен превышать 10 МБ.");
  let bitmap: ImageBitmap;
  try { bitmap = await createImageBitmap(file); } catch { throw new Error("Не удалось открыть фото. Выберите другой файл."); }
  const ratio = Math.min(1, 2400 / Math.max(bitmap.width, bitmap.height)); const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(bitmap.width * ratio)); canvas.height = Math.max(1, Math.round(bitmap.height * ratio));
  const context = canvas.getContext("2d"); if (!context) { bitmap.close(); return file; }
  context.drawImage(bitmap, 0, 0, canvas.width, canvas.height); bitmap.close();
  const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, "image/webp", 0.88));
  if (!blob || (ratio === 1 && blob.size > file.size)) return file;
  return new File([blob], file.name.replace(/\.[^.]+$/, "") + ".webp", { type: "image/webp" });
}
