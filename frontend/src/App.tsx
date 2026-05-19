import { useState } from "react";
import { useQuery } from "react-query";
import { getComfyStatus, getToken, clearToken } from "./api/client";
import { SessionPanel } from "./components/SessionPanel";
import { CharacterPanel } from "./components/CharacterPanel";
import { PromptEditor } from "./components/PromptEditor";
import { Gallery } from "./components/Gallery";
import { LoginPage } from "./components/LoginPage";

type SideTab = "sessions" | "characters";

export default function App() {
  const [authed, setAuthed] = useState(() => !!getToken());
  const [selectedSession, setSelectedSession] = useState<number | null>(null);
  const [sideTab, setSideTab] = useState<SideTab>("sessions");

  const { data: status } = useQuery("comfyStatus", getComfyStatus, {
    refetchInterval: 10_000,
    enabled: authed,
    retry: false,
    onError: (err: any) => {
      if (err?.response?.status === 401) setAuthed(false);
    },
  });

  if (!authed) {
    return <LoginPage onLogin={() => setAuthed(true)} />;
  }

  const handleLogout = () => {
    clearToken();
    setAuthed(false);
  };

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-72 shrink-0 flex flex-col bg-zinc-900 border-r border-zinc-800">
        {/* Logo + status */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-zinc-800">
          <span className="font-bold text-lg tracking-tight">PicInsta</span>
          <div className="flex items-center gap-2">
            <span
              title="ComfyUI status"
              className={`h-2 w-2 rounded-full ${status?.online ? "bg-green-500" : "bg-red-500"}`}
            />
            <button
              onClick={handleLogout}
              title="Sign out"
              className="text-xs text-zinc-500 hover:text-zinc-300 transition-colors"
            >
              Sign out
            </button>
          </div>
        </div>

        {/* Tab switcher */}
        <div className="flex border-b border-zinc-800">
          {(["sessions", "characters"] as SideTab[]).map((tab) => (
            <button
              key={tab}
              className={`flex-1 py-2 text-xs font-semibold uppercase tracking-wider transition-colors ${
                sideTab === tab ? "text-violet-400 border-b-2 border-violet-500" : "text-zinc-500 hover:text-zinc-300"
              }`}
              onClick={() => setSideTab(tab)}
            >
              {tab}
            </button>
          ))}
        </div>

        {/* Tab content */}
        <div className="flex-1 overflow-y-auto p-4">
          {sideTab === "sessions" ? (
            <SessionPanel selectedId={selectedSession} onSelect={setSelectedSession} />
          ) : (
            <CharacterPanel />
          )}
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 flex flex-col overflow-hidden">
        {/* Prompt area */}
        <div className="border-b border-zinc-800 bg-zinc-900 overflow-y-auto" style={{ maxHeight: "55vh" }}>
          <div className="p-5 max-w-2xl mx-auto">
            <PromptEditor sessionId={selectedSession} />
          </div>
        </div>

        {/* Gallery */}
        <div className="flex-1 overflow-hidden bg-zinc-950">
          <Gallery sessionId={selectedSession} />
        </div>
      </main>
    </div>
  );
}
