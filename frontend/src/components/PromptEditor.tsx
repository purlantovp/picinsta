import { useState, useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "react-query";
import { generate, getCheckpoints, getSessions, type GenerateRequest } from "../api/client";

interface Props {
  sessionId: number | null;
}

const DEFAULTS = {
  prompt: "",
  negative_prompt: "",
  width: 512,
  height: 512,
  steps: 20,
  cfg: 7,
  seed: -1,
  checkpoint: "",
};

export function PromptEditor({ sessionId }: Props) {
  const qc = useQueryClient();
  const [form, setForm] = useState(DEFAULTS);

  const { data: checkpoints = [] } = useQuery("checkpoints", getCheckpoints);
  const { data: sessions = [] } = useQuery("sessions", getSessions);

  useEffect(() => {
    if (checkpoints.length && !form.checkpoint) {
      setForm((f) => ({ ...f, checkpoint: checkpoints[0] }));
    }
  }, [checkpoints]);

  useEffect(() => {
    if (sessionId) {
      const sess = sessions.find((s: { id: number; character?: { trigger_words?: string; default_negative?: string } }) => s.id === sessionId);
      const char = sess?.character;
      if (char) {
        setForm((f) => ({
          ...f,
          prompt: char.trigger_words ? char.trigger_words + ", " + f.prompt : f.prompt,
          negative_prompt: f.negative_prompt || char.default_negative,
        }));
      }
    }
  }, [sessionId]);

  const mut = useMutation(
    (req: GenerateRequest) => generate(req),
    {
      onSuccess: () => {
        qc.invalidateQueries(["generations", sessionId]);
      },
    }
  );

  const set = (key: keyof typeof DEFAULTS) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const val = e.target.type === "number" ? Number(e.target.value) : e.target.value;
    setForm((f) => ({ ...f, [key]: val }));
  };

  const handleSubmit = () => {
    if (!sessionId) return;
    mut.mutate({ ...form, session_id: sessionId });
  };

  const sizes = [512, 640, 768, 896, 1024];

  return (
    <div className="flex flex-col gap-4">
      {!sessionId && (
        <div className="rounded-lg bg-zinc-800 p-4 text-zinc-400 text-sm">
          Select or create a session to start generating.
        </div>
      )}

      <div className="flex flex-col gap-2">
        <label className="label">Prompt</label>
        <textarea
          className="input h-28 resize-none"
          placeholder="A portrait of a woman, cinematic lighting, 4k..."
          value={form.prompt}
          onChange={set("prompt")}
          disabled={!sessionId}
        />
      </div>

      <div className="flex flex-col gap-2">
        <label className="label">Negative prompt</label>
        <textarea
          className="input h-16 resize-none"
          placeholder="blurry, low quality, bad anatomy..."
          value={form.negative_prompt}
          onChange={set("negative_prompt")}
          disabled={!sessionId}
        />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label">Width</label>
          <select className="input" value={form.width} onChange={set("width")} disabled={!sessionId}>
            {sizes.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <div>
          <label className="label">Height</label>
          <select className="input" value={form.height} onChange={set("height")} disabled={!sessionId}>
            {sizes.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <div>
          <label className="label">Steps</label>
          <input type="number" className="input" min={1} max={150} value={form.steps} onChange={set("steps")} disabled={!sessionId} />
        </div>
        <div>
          <label className="label">CFG scale</label>
          <input type="number" className="input" min={1} max={30} step={0.5} value={form.cfg} onChange={set("cfg")} disabled={!sessionId} />
        </div>
        <div>
          <label className="label">Seed (-1 = random)</label>
          <input type="number" className="input" value={form.seed} onChange={set("seed")} disabled={!sessionId} />
        </div>
        <div>
          <label className="label">Checkpoint</label>
          <select className="input" value={form.checkpoint} onChange={set("checkpoint")} disabled={!sessionId}>
            {checkpoints.length === 0 && <option value="">No models found</option>}
            {checkpoints.map((c: string) => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
      </div>

      <button
        className="btn-primary py-3 text-base font-semibold"
        disabled={!sessionId || !form.prompt.trim() || mut.isLoading}
        onClick={handleSubmit}
      >
        {mut.isLoading ? "Queuing…" : "Generate"}
      </button>

      {mut.isError && (
        <p className="text-red-400 text-sm">{String((mut.error as Error).message)}</p>
      )}
    </div>
  );
}
