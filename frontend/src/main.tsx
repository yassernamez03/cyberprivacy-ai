import { Chat, Reports } from "./chat";
import { lazy, Suspense } from "react";
const Evaluation = lazy(() =>
  import("./evaluation").then((m) => ({ default: m.Evaluation })),
);
import { Review } from "./review";
import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  NavLink,
  Navigate,
  useLocation,
} from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import i18n from "i18next";
import {
  ShieldCheck,
  ScanText,
  ChartColumn,
  Files,
  MessageSquareLock,
  Settings,
  Menu,
  Trash2,
  Moon,
  Sun,
  Server,
} from "lucide-react";
import { api, type Doc, type Health } from "./api";
import { Import } from "./import";
import { Button } from "./components/ui/button";
import "@fontsource-variable/inter";
import "./style.css";

const client = new QueryClient({
  defaultOptions: { queries: { retry: false } },
});
void i18n.init({
  lng: localStorage.lang || "en",
  resources: { en: {}, fr: {} },
});
function App() {
  const [lang, language] = useState(i18n.language),
    [theme, mode] = useState(localStorage.theme || "light");
  const [open, drawer] = useState(false),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [nonce, reset] = useState(0);
  const dialog = useRef<HTMLDialogElement>(null);
  const path = useLocation().pathname;
  const t: Translator = (en, fr) => (lang === "fr" ? fr : en);
  const pages = [
    ["scan", t("Privacy Scanner", "Analyse privée"), ScanText],
    ["chat", t("Secure Chat", "Chat sécurisé"), MessageSquareLock],
    ["evaluation", t("Model Evaluation", "Évaluation"), ChartColumn],
    ["reports", t("Reports", "Rapports"), Files],
    ["settings", t("Settings", "Paramètres"), Settings],
  ] as const;
  const { data: h } = useQuery({
    queryKey: ["health"],
    queryFn: () => api<Health>("health"),
    refetchInterval: 30000,
  });
  const { data: session } = useQuery({
    queryKey: ["session", nonce],
    queryFn: () => api<{ ttl: number }>("sessions", {}),
    staleTime: Infinity,
  });
  const doc = useQuery({
    queryKey: [path === "/scan" ? "document" : "inactive", nonce],
    queryFn: () => api<Doc | null>("documents/current"),
    enabled: !!session && path === "/scan",
    gcTime: 0,
    refetchOnWindowFocus: false,
  });
  useEffect(() => {
    document.documentElement.lang = lang;
    localStorage.lang = lang;
    void i18n.changeLanguage(lang);
  }, [lang]);
  useEffect(() => {
    localStorage.theme = theme;
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  function flush() {
    client.clear();
    reset((n) => n + 1);
  }
  async function run(fn: () => Promise<void>) {
    wait(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      const code = (e as Error).message;
      if (code === "expired") flush();
      fail(code);
    } finally {
      wait(false);
    }
  }
  function load(value: string | File | File[]) {
    void run(async () => {
      const data = new FormData();
      const files =
        typeof value === "string" ? [] : Array.isArray(value) ? value : [value];
      if (
        files.length > 4 ||
        (h && files.reduce((a, f) => a + f.size, 0) > h.size)
      )
        throw Error("batch_limit");
      files.forEach((f) => data.append(files.length > 1 ? "files" : "file", f));
      const d = await api<Doc>(
        typeof value === "string"
          ? "documents/text"
          : files.length > 1
            ? "documents/batch"
            : "documents",
        typeof value === "string" ? { text: value } : data,
      );
      client.setQueryData(["document", nonce], d);
    });
  }
  useEffect(() => {
    if (!session) return;
    const timeout = () => {
      client.clear();
      location.reload();
    };
    let timer = setTimeout(timeout, session.ttl * 1000);
    const touch = () => {
      clearTimeout(timer);
      timer = setTimeout(timeout, session.ttl * 1000);
    };
    window.addEventListener("pointerdown", touch);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("pointerdown", touch);
    };
  }, [session]);
  const d = doc.data;
  const messages: Record<string, string> = {
    glyph: t(
      "Some characters cannot be printed safely. Download TXT instead.",
      "Certains caractères ne peuvent pas être imprimés. Téléchargez le TXT.",
    ),
    pdf_limit: t(
      "Too many pages for PDF. Use TXT.",
      "Trop de pages pour le PDF. Utilisez le TXT.",
    ),
    batch_limit: t(
      "Choose up to four files within the total upload limit.",
      "Choisissez au maximum quatre fichiers dans la limite totale indiquée.",
    ),
    conflict: t(
      "Invalid bounds or overlapping masks. Keep one or adjust the range.",
      "Positions incorrectes ou masques superposés. Ajustez les limites.",
    ),
    stale: t(
      "This revision has changed. Reload.",
      "La version a changé. Rechargez.",
    ),
    ner: t("Train the detector first.", "Entraînez d’abord le détecteur."),
    citation: t(
      "Answer withheld due to an unknown reference.",
      "Réponse bloquée, référence inconnue.",
    ),
    withheld: t(
      "Answer withheld by the privacy check.",
      "Réponse bloquée par le contrôle de confidentialité.",
    ),
    unsafe: t(
      "Rephrase your question without personal information.",
      "Reformulez sans données personnelles.",
    ),
    timeout: t("Local generation timed out.", "Délai de génération dépassé."),
    ollama: t(
      "Start Ollama and install the configured model.",
      "Démarrez Ollama et installez le modèle configuré.",
    ),
    busy: t("Service busy. Retry shortly.", "Service occupé. Réessayez."),
    invalid: t(
      "Check the file type, encoding or selection.",
      "Vérifiez le format, l’encodage ou la sélection.",
    ),
    expired: t(
      "Session expired. Start again.",
      "Session expirée. Recommencez.",
    ),
    ocr: t(
      "Image-only PDF. Select a text PDF.",
      "PDF image. Choisissez un PDF texte.",
    ),
    limit: t(
      "Limit exceeded. Split the document.",
      "Limite dépassée. Divisez le document.",
    ),
    encrypted: t(
      "Encrypted PDF unsupported.",
      "PDF chiffré non pris en charge.",
    ),
    empty: t("Empty document.", "Document vide."),
  };
  const nav = (
    <>
      <div className="brand">
        <ShieldCheck />
        CyberPrivacy
      </div>
      <nav>
        {pages.map(([url, title, Icon]) => (
          <NavLink
            key={url}
            to={"/" + url}
            onClick={() => {
              drawer(false);
              fail("");
            }}
          >
            <Icon />
            {title}
          </NavLink>
        ))}
      </nav>
      <div className="status">
        <Server />
        <div>
          {t("Local API", "API locale")} ·{" "}
          {h ? t("Online", "En ligne") : t("Offline", "Hors ligne")}
          <small>
            {h?.ner
              ? "NER · " + h.ner
              : t("NER unavailable", "NER indisponible")}
          </small>
        </div>
      </div>
    </>
  );
  const switching = (
    <>
      <Button variant="ghost" onClick={() => language(t("fr", "en"))}>
        {t("FR", "EN")}
      </Button>
      <Button
        aria-label={t("Theme", "Thème")}
        variant="ghost"
        onClick={() => mode(theme === "dark" ? "light" : "dark")}
      >
        {theme === "dark" ? <Sun /> : <Moon />}
      </Button>
    </>
  );
  return (
    <>
      <aside className={open ? "open" : ""}>{nav}</aside>
      {open && (
        <button
          aria-label={t("Close", "Fermer")}
          className="veil"
          onClick={() => drawer(false)}
        />
      )}
      <main>
        <header>
          <div className="row">
            <button
              className="mobile"
              aria-label="Menu"
              onClick={() => drawer(true)}
            >
              <Menu />
            </button>
            <h1>{pages.find(([url]) => path === "/" + url)?.[1]}</h1>
          </div>
          <div className="row tools">
            {switching}
            <Button
              variant="outline"
              disabled={busy}
              aria-label={t("Clear session", "Effacer la session")}
              onClick={() => dialog.current?.showModal()}
            >
              <Trash2 />
              <span>{t("Clear session", "Effacer la session")}</span>
            </Button>
          </div>
        </header>
        <dialog ref={dialog}>
          <form method="dialog" className="stack">
            <h3>
              {t(
                "Clear all documents and chat?",
                "Effacer tous les documents et le chat ?",
              )}
            </h3>
            <div className="row">
              <Button variant="outline">{t("Cancel", "Annuler")}</Button>
              <Button
                onClick={() =>
                  void run(async () => {
                    await api("sessions/current", undefined, "DELETE");
                    flush();
                  })
                }
              >
                {t("Clear", "Effacer")}
              </Button>
            </div>
          </form>
        </dialog>
        <div className="content" key={nonce}>
          {(error || doc.error) && (
            <div className="warning spread" role="alert">
              {messages[error] ||
                t(
                  "Request failed. Check the session and local services.",
                  "Échec. Vérifiez la session et les services locaux.",
                )}
              <button onClick={() => location.reload()}>
                {t("Reload", "Recharger")}
              </button>
            </div>
          )}
          {busy && (
            <p role="status">{t("Processing locally…", "Traitement local…")}</p>
          )}
          <fieldset disabled={busy}>
            <Routes>
              <Route
                path="/chat"
                element={session && <Chat t={t} run={run} h={h} lang={lang} />}
              />
              <Route path="/reports" element={session && <Reports t={t} />} />
              <Route
                path="/evaluation"
                element={
                  <Suspense fallback={t("Loading…", "Chargement…")}>
                    <Evaluation t={t} />
                  </Suspense>
                }
              />
              <Route
                path="/scan"
                element={
                  !session || !h || doc.isPending ? (
                    <p>
                      {t(
                        "Connecting to local API…",
                        "Connexion à l’API locale…",
                      )}
                    </p>
                  ) : d ? (
                    <Review
                      key={d.revision}
                      t={t}
                      d={d}
                      run={run}
                      ready={!!h.ner}
                      health={h}
                      save={(v) => client.setQueryData(["document", nonce], v)}
                      change={() => dialog.current?.showModal()}
                    />
                  ) : (
                    <Import t={t} h={h} load={load} />
                  )
                }
              />
              <Route
                path="/settings"
                element={
                  <section className="card stack">
                    <h3>
                      {t("Language and appearance", "Langue et apparence")}
                    </h3>
                    <div className="row">
                      {switching}
                      <select
                        aria-label={t("Appearance", "Apparence")}
                        value={theme}
                        onChange={(e) => mode(e.target.value)}
                      >
                        <option value="system">{t("System", "Système")}</option>
                        <option value="light">{t("Light", "Clair")}</option>
                        <option value="dark">{t("Dark", "Sombre")}</option>
                      </select>
                    </div>
                    <p>
                      NER · {h?.ner} · {h?.checkpoint?.slice(0, 12)} <br />
                      {t("Standard threshold", "Seuil standard")} ·{" "}
                      {h?.threshold} · {t("High recall", "Rappel élevé")} ·{" "}
                      {h?.review}
                    </p>
                    <p>
                      Ollama · {h?.model} ·{" "}
                      {h?.installed
                        ? t("Ready", "Prêt")
                        : h?.ollama
                          ? t("Model missing", "Modèle absent")
                          : t("Offline", "Hors ligne")}
                    </p>
                    <p>
                      {t(
                        "Server memory only. Idle expiry in minutes",
                        "En mémoire serveur. Expiration après inactivité en minutes",
                      )}{" "}
                      · {(session?.ttl || 0) / 60}
                    </p>
                  </section>
                }
              />
              <Route path="*" element={<Navigate to="/scan" replace />} />
            </Routes>
          </fieldset>
        </div>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </QueryClientProvider>,
);
