import { useState, useRef } from "react";
import { useQuery, useMutation, useQueryClient } from "react-query";
import {
  getCharacters,
  createCharacter,
  deleteCharacter,
  uploadReferenceImage,
  type Character,
} from "../api/client";

export function CharacterPanel() {
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const [form, setForm] = useState({ name: "", description: "", trigger_words: "", default_negative: "" });
  const [uploadingId, setUploadingId] = useState<number | null>(null);

  const { data: characters = [] } = useQuery("characters", getCharacters);

  const createMut = useMutation(() => createCharacter(form), {
    onSuccess: () => {
      qc.invalidateQueries("characters");
      setForm({ name: "", description: "", trigger_words: "", default_negative: "" });
    },
  });

  const deleteMut = useMutation((id: number) => deleteCharacter(id), {
    onSuccess: () => qc.invalidateQueries("characters"),
  });

  const handleFileUpload = async (char: Character) => {
    setUploadingId(char.id);
    fileRef.current?.click();
    const onFile = async (e: Event) => {
      const file = (e.target as HTMLInputElement).files?.[0];
      if (file) await uploadReferenceImage(char.id, file);
      qc.invalidateQueries("characters");
      setUploadingId(null);
      fileRef.current?.removeEventListener("change", onFile);
    };
    fileRef.current?.addEventListener("change", onFile, { once: true });
  };

  return (
    <div className="flex flex-col gap-3">
      <h2 className="text-xs font-semibold uppercase tracking-widest text-zinc-400">Characters</h2>

      <div className="flex flex-col gap-1">
        {(["name", "description", "trigger_words", "default_negative"] as const).map((field) => (
          <input
            key={field}
            className="input"
            placeholder={field.replace("_", " ")}
            value={form[field]}
            onChange={(e) => setForm((f) => ({ ...f, [field]: e.target.value }))}
          />
        ))}
        <button
          className="btn-primary"
          disabled={!form.name.trim() || createMut.isLoading}
          onClick={() => createMut.mutate()}
        >
          + New Character
        </button>
      </div>

      <input ref={fileRef} type="file" accept="image/*" className="hidden" />

      <ul className="flex flex-col gap-2 mt-1">
        {characters.map((c: Character) => (
          <li key={c.id} className="rounded-lg bg-zinc-800 p-3 text-sm flex flex-col gap-1">
            <div className="flex justify-between items-center">
              <span className="font-medium">{c.name}</span>
              <button
                className="text-zinc-500 hover:text-red-400 text-xs"
                onClick={() => deleteMut.mutate(c.id)}
              >
                ✕
              </button>
            </div>
            {c.description && <p className="text-zinc-400 text-xs">{c.description}</p>}
            {c.trigger_words && (
              <p className="text-violet-400 text-xs font-mono truncate">{c.trigger_words}</p>
            )}
            <button
              className="btn-secondary text-xs mt-1"
              onClick={() => handleFileUpload(c)}
              disabled={uploadingId === c.id}
            >
              {c.reference_image_path ? "Replace ref image" : "Upload ref image"}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
