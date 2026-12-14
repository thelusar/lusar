"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { Product } from "./catalog";
import { api, RequestError } from "./client";
export function useAutosave(initial: Product, onSaved: (p: Product) => void) {
  const [product, setProduct] = useState(initial);
  const [state, setState] = useState<"saved" | "pending" | "saving" | "error">("saved");
  const [error, setError] = useState(""); const [conflict, setConflict] = useState(false);
  const current = useRef(initial), version = useRef(initial.version), revision = useRef(0), dirty = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null), running = useRef<Promise<boolean> | null>(null), alive = useRef(true);
  const callback = useRef(onSaved); callback.current = onSaved;
  const save = useCallback(async (): Promise<boolean> => {
    if (timer.current) clearTimeout(timer.current);
    if (running.current) return running.current;
    const task = async () => {
      while (dirty.current && alive.current) {
        const snapshot = current.current, r = revision.current;
        setState("saving"); setError("");
        try {
          const result = await api<{product:Product}>("/api/catalog/product/" + snapshot.id, "PATCH", { ...snapshot, version: version.current });
          version.current = result.product.version; callback.current(result.product);
          if (r === revision.current) { current.current = result.product; dirty.current = false; if (alive.current) setProduct(result.product); }
          else { current.current = { ...current.current, version: version.current }; if (alive.current) setProduct(current.current); }
          if (alive.current) setConflict(false);
        } catch (err) {
          if (alive.current) { setState("error"); setError(err instanceof Error ? err.message : "Нет связи. Правки остаются в форме."); setConflict(err instanceof RequestError && err.status === 409 && !err.message.includes("артикул")); }
          return false;
        }
      }
      if (alive.current) setState("saved"); return true;
    };
    running.current = task(); const ok = await running.current; running.current = null; return ok;
  }, []);
  const change = useCallback((updater: (p: Product) => Product) => {
    current.current = updater(current.current); revision.current++; dirty.current = true;
    setProduct(current.current); setState("pending"); setError("");
    if (timer.current) clearTimeout(timer.current); timer.current = setTimeout(() => void save(), 800);
  }, [save]);
  const replace = useCallback((p: Product) => { if (timer.current) clearTimeout(timer.current); current.current = p; version.current = p.version; dirty.current = false; setProduct(p); setState("saved"); setError(""); setConflict(false); callback.current(p); }, []);
  const recover = useCallback(async () => {
    if (running.current) await running.current;
    const result = await api<{product:Product}>("/api/catalog/product/" + current.current.id);
    const local = current.current;
    version.current = result.product.version;
    current.current = { ...local, photos: result.product.photos, version: version.current, status: "draft" };
    dirty.current = true; revision.current++; setProduct(current.current); setConflict(false);
    return save();
  }, [save]);
  useEffect(() => {
    alive.current = true;
    const unload = (e: BeforeUnloadEvent) => { if (dirty.current) { e.preventDefault(); e.returnValue = ""; } };
    const online = () => { if (dirty.current) void save(); };
    window.addEventListener("beforeunload", unload); window.addEventListener("online", online);
    return () => { alive.current = false; if (timer.current) clearTimeout(timer.current); window.removeEventListener("beforeunload", unload); window.removeEventListener("online", online); };
  }, [save]);
  return { product, current, state, error, conflict, change, save, replace, recover };
}
