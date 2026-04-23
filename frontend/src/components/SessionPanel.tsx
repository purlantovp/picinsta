import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "react-query";
import { getSessions, createSession, deleteSession, getCharacters, type Session } from "../api/client";

interface Props {
  selectedId: number | null;
  onSelect: (id: number) => void;
}

export function SessionPanel({ selectedId, onSelect }: Props) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [charId, setCharId] = useState<number | null>(null);

  const { data: sessions = [] } = useQuery("sessions", getSessions);
  const { data: characters = [] } = useQuery("characters", getCharacters);

  const createMut = useMutation(
    () => createSession({ name, character_id: charId }),
    {
      onSuccess: () => {
        qc.invalidateQueries("sessions");
        setName("");
      },
    }
  );

  const deleteMut = useMutation(
    (id: number) => deleteSession(id),
    { onSuccess: () => qc.invalidateQueries("sessions") }
  );

  return (
    <div className="flex flex-col gap-3">
      <h2 className="text-xs font-semibold uppercase tracking-widest text-zinc-400">Sessions</h2>

      <div className="flex flex-col gap-1">
        <input
          className="input"
          placeholder="Session name"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <select
          className="input"
          value={charId ?? ""}
          onChange={(e) => setCharId(e.target.value ? Number(e.target.value) : null)}
        >
          <option value="">No character</option>
          {characters.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
        <button
          className="btn-primary"
          disabled={!name.trim() || createMut.isLoading}
          onClick={() => createMut.mutate()}
        >
          + New Session
        </button>
      </div>

      <ul className="flex flex-col gap-1 mt-1">
        {sessions.map((s: Session) => (
          <li
            key={s.id}
            className={`flex items-center justify-between rounded-lg px-3 py-2 cursor-pointer text-sm transition-colors ${
              s.id === selectedId ? "bg-violet-700" : "hover:bg-zinc-800"
            }`}
            onClick={() => onSelect(s.id)}
          >
            <span className="truncate">{s.name}</span>
            <button
              className="ml-2 text-zinc-500 hover:text-red-400 text-xs shrink-0"
              onClick={(e) => { e.stopPropagation(); deleteMut.mutate(s.id); }}
            >
              ✕
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
