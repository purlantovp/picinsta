import { useEffect } from "react";
import { useQuery, useQueryClient } from "react-query";
import { getGenerations, getGeneration, type Generation } from "../api/client";

interface Props {
  sessionId: number | null;
}

const STATUS_COLOR: Record<string, string> = {
  queued: "text-yellow-400",
  running: "text-blue-400",
  done: "text-green-400",
};

function GenerationCard({ gen, onRefresh }: { gen: Generation; onRefresh: () => void }) {
  useEffect(() => {
    if (gen.status === "queued" || gen.status === "running") {
      const t = setInterval(onRefresh, 3000);
      return () => clearInterval(t);
    }
  }, [gen.status, onRefresh]);

  const statusColor = gen.status.startsWith("error")
    ? "text-red-400"
    : STATUS_COLOR[gen.status] ?? "text-zinc-400";

  return (
    <div className="rounded-xl bg-zinc-800 overflow-hidden flex flex-col">
      {gen.image_paths.length > 0 ? (
        <div className="grid grid-cols-1 gap-0.5">
          {gen.image_paths.map((path) => (
            <img
              key={path}
              src={`/outputs/${path}`}
              alt={gen.prompt}
              className="w-full object-cover"
              loading="lazy"
            />
          ))}
        </div>
      ) : (
        <div className="aspect-square flex items-center justify-center bg-zinc-900 text-zinc-600 text-sm">
          {gen.status === "queued" || gen.status === "running" ? (
            <span className="animate-pulse">Generating…</span>
          ) : (
            "No output"
          )}
        </div>
      )}

      <div className="p-3 flex flex-col gap-1">
        <p className="text-xs text-zinc-300 line-clamp-2">{gen.prompt}</p>
        <div className="flex justify-between items-center mt-1">
          <span className={`text-xs font-mono ${statusColor}`}>{gen.status}</span>
          <span className="text-xs text-zinc-500">
            {new Date(gen.created_at).toLocaleTimeString()}
          </span>
        </div>
        {gen.image_paths.length > 0 && (
          <a
            href={`/outputs/${gen.image_paths[0]}`}
            download
            className="text-xs text-violet-400 hover:underline mt-1"
          >
            Download
          </a>
        )}
      </div>
    </div>
  );
}

export function Gallery({ sessionId }: Props) {
  const qc = useQueryClient();

  const { data: generations = [], refetch } = useQuery(
    ["generations", sessionId],
    () => (sessionId ? getGenerations(sessionId) : Promise.resolve([])),
    { enabled: !!sessionId, refetchInterval: false }
  );

  const refreshGen = async (id: number) => {
    const updated = await getGeneration(id);
    qc.setQueryData<Generation[]>(["generations", sessionId], (prev = []) =>
      prev.map((g) => (g.id === updated.id ? updated : g))
    );
  };

  if (!sessionId) {
    return (
      <div className="flex items-center justify-center h-full text-zinc-600 text-sm">
        No session selected
      </div>
    );
  }

  if (generations.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-zinc-600 text-sm">
        No generations yet — write a prompt and hit Generate
      </div>
    );
  }

  return (
    <div className="grid grid-cols-2 xl:grid-cols-3 gap-4 p-4 overflow-y-auto">
      {generations.map((gen: Generation) => (
        <GenerationCard
          key={gen.id}
          gen={gen}
          onRefresh={() => refreshGen(gen.id)}
        />
      ))}
    </div>
  );
}
