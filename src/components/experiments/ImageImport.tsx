"use client";

import { type FormEvent, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { IMAGE_FAMILIES } from "@/data/fixtures";
import { api } from "@/lib/backend";
import type { ImageFamilyId } from "@/types/ekayantra";
import { Select } from "@/components/ui/Select";

type Item = { name: string; image: string; question: string; answer: string; confirmed: boolean };

function readImage(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("Could not read an image."));
    reader.readAsDataURL(file);
  });
}

export function ImageImport({ family }: { family?: ImageFamilyId }) {
  const [items, setItems] = useState<Item[]>([]);
  const [name, setName] = useState("My image experiment");
  const [selectedFamily, setSelectedFamily] = useState<ImageFamilyId>("object-scenes");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const router = useRouter();
  const lock = useRef(false);
  const requestKey = useRef<string | null>(null);
  const reviewed = items.filter(item => item.confirmed).length;
  const ready = items.length > 0 && reviewed === items.length && name.trim().length >= 3;

  async function read(files: FileList | null) {
    if (!files?.length || lock.current) return;
    setError("");
    const list = Array.from(files).filter(file => /\.(png|jpe?g|webp)$/i.test(file.name));
    if (!list.length || list.length > 25) {
      setError("Select 1–25 PNG, JPEG or WebP images.");
      return;
    }
    if (list.some(file => file.size > 8_000_000) || list.reduce((total, file) => total + file.size, 0) > 36_000_000) {
      setError("Use images under 8 MB and a batch under 36 MB.");
      return;
    }
    lock.current = true;
    setBusy(true);
    try {
      setItems(await Promise.all(list.map(async file => ({
        name: file.name, image: await readImage(file), question: "", answer: "", confirmed: false,
      }))));
      requestKey.current = null;
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not read the selected images.");
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  function updateItem(index: number, changes: Partial<Item>) {
    requestKey.current = null;
    setItems(current => current.map((item, i) => i === index ? { ...item, ...changes } : item));
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!ready || lock.current) return;
    lock.current = true;
    setBusy(true);
    setError("");
    try {
      requestKey.current ??= crypto.randomUUID();
      const record = await api<{ id: string }>("/images/import", {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": requestKey.current },
        body: JSON.stringify({
          name: name.trim(),
          family: family ?? selectedFamily,
          images: items.map(item => ({
            ...item, question: item.question.trim(), answer: item.answer.trim(), image: item.image.split(",")[1],
          })),
        }),
      });
      router.push("/experiments/" + record.id);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not save images.");
      lock.current = false;
      setBusy(false);
    }
  }

  return (
    <form className="panel space-y-5" aria-label="Upload images" aria-busy={busy} onSubmit={save}>
      <header className="page-heading">
        <div>
          <h2 className="text-xl font-semibold">Build from your images</h2>
          <p>Upload an image, write a question, and confirm its answer before saving.</p>
        </div>
      </header>
      <div className="upload-actions">
        <label className="import-zone">Choose images
          <input type="file" multiple accept="image/png,image/jpeg,image/webp" disabled={busy} onChange={event => void read(event.target.files)} />
        </label>
        <label className="import-zone">Choose a folder
          <input type="file" multiple {...{ webkitdirectory: "" }} disabled={busy} onChange={event => void read(event.target.files)} />
        </label>
      </div>
      <p className="text-sm text-muted">Up to 25 PNG, JPEG or WebP files, 8 MB and 32 MP each, with a 36 MB batch limit. Large images are resized to about 4 MP for evaluation.</p>
      {items.length > 0 && <>
        <div className="upload-actions">
          <label className="form-field">Experiment name
            <input required minLength={3} maxLength={80} value={name} disabled={busy}
              onChange={event => { requestKey.current = null; setName(event.target.value); }} />
          </label>
          {!family && <label className="form-field">Image family
            <Select aria-label="Image family" value={selectedFamily} disabled={busy}
              onChange={event => { requestKey.current = null; setSelectedFamily(event.target.value as ImageFamilyId); }}>
              {IMAGE_FAMILIES.filter(option => option.available).map(option =>
                <option key={option.id} value={option.id}>{option.label}</option>)}
            </Select>
          </label>}
        </div>
        <div className="upload-review">
          {items.map((item, index) => <article className="panel space-y-3" key={index}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={item.image} alt={item.name} />
            <strong>{item.name}</strong>
            <label className="form-field">Question
              <input required minLength={3} maxLength={1000} value={item.question} disabled={busy}
                onChange={event => updateItem(index, { question: event.target.value, confirmed: false })} />
            </label>
            <label className="form-field">Reference answer
              <input required maxLength={200} value={item.answer} disabled={busy}
                onChange={event => updateItem(index, { answer: event.target.value, confirmed: false })} />
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={item.confirmed} disabled={busy || item.question.trim().length < 3 || !item.answer.trim()}
                onChange={event => updateItem(index, { confirmed: event.target.checked })} />
              I confirmed this answer from the image.
            </label>
          </article>)}
        </div>
      </>}
      {error && <p role="alert" className="text-sm text-red-800">{error}</p>}
      <div className="space-y-2">
        <p className="text-sm text-muted" role="status">
          {items.length === 0 ? "Choose an image to start." :
            reviewed < items.length ? `${reviewed}/${items.length} reviewed. Confirm every answer before saving.` :
            name.trim().length < 3 ? "Enter an experiment name with at least 3 characters." :
            "Saving opens the experiment, where you can select a model and run an evaluation."}
        </p>
        <button className="primary-action" type="submit" disabled={busy || !ready}>
          {busy ? "Working…" : "Save reviewed experiment"}
        </button>
      </div>
    </form>
  );
}
