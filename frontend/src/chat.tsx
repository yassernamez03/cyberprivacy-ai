import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Send, ShieldCheck, Trash2 } from "lucide-react";
import { Button } from "./components/ui/button";
import { api, type Health } from "./api";
import type { Common } from "./review";
type Plan = {
  id: string;
  revision: string;
  question: string;
  changed: boolean;
  payload: unknown;
  context: Record<string, string>;
  bytes: number;
  total: number;
  version: string;
};
type Message = { plan: Plan; answer: string; citations: string[]; ms: number };
type Context = { revision: string; masked: string; history: Message[] };
function Inspector({
  p,
  t,
  sent,
  expanded,
}: {
  p: Plan;
  t: Translator;
  sent?: boolean;
  expanded?: boolean;
}) {
  return (
    <details open={expanded}>
      <summary>
        {sent
          ? t("Sent payload", "Requête envoyée")
          : t("Inspect before sending", "Inspecter avant envoi")}{" "}
        · {p.version} · {p.bytes} B
      </summary>
      <pre className="code">{JSON.stringify(p.payload, null, 2)}</pre>
    </details>
  );
}
export function Chat({
  t,
  run,
  h,
  lang,
}: Common & { h?: Health; lang: string }) {
  const {
    data: c,
    isPending,
    error,
    refetch,
  } = useQuery({
    queryKey: ["chat"],
    queryFn: () => api<Context | null>("chat"),
    gcTime: 0,
  });
  const [value, set] = useState(""),
    [draft, preview] = useState<{
      plan: Plan;
      lang: string;
      inspected: boolean;
    }>();
  if (isPending) return <p>{t("Loading…", "Chargement…")}</p>;
  if (error)
    return (
      <p role="alert">
        {t("Session unavailable. Reload.", "Session indisponible. Rechargez.")}
      </p>
    );
  if (!c)
    return (
      <section className="card stack">
        <h2>
          {t("Approve a document first", "Approuvez d’abord un document")}
        </h2>
        <p>
          {t(
            "Only approved, masked text is available here.",
            "Seul le texte masqué et approuvé est accessible ici.",
          )}
        </p>
        <Button asChild>
          <Link to="/scan">{t("Open scanner", "Ouvrir l’analyse")}</Link>
        </Button>
      </section>
    );
  const revision = c.revision;
  const plan =
    draft?.plan.revision === revision && draft.lang === lang
      ? draft.plan
      : undefined;
  const change = (q: string) => {
    set(q);
    preview(undefined);
  };
  const clear = () =>
    run(async () => {
      await api("chat", undefined, "DELETE");
      change("");
      await refetch();
    });
  const sendLocally = (inspectOnly: boolean) =>
    run(async () => {
      const checked =
        plan ??
        (await api<Plan>("chat/preflight", {
          question: value,
          revision,
          lang,
        }));
      if (inspectOnly || (!plan && checked.changed)) {
        preview({ plan: checked, lang, inspected: inspectOnly });
        return;
      }
      // Preflight tokens are single use. Retry by checking the question again.
      preview(undefined);
      await api("chat/messages", { revision, id: checked.id });
      change("");
      await refetch();
    });
  return (
    <div className="grid2 conversation">
      <section className="card stack">
        <div className="row">
          <ShieldCheck />
          <h3>{t("Approved text", "Texte approuvé")}</h3>
        </div>
        <pre>{c.masked}</pre>
      </section>
      <section className="card stack">
        <div className="spread">
          <h3>{h?.model}</h3>
          <Button variant="ghost" onClick={clear}>
            <Trash2 />
            {t("Clear chat", "Effacer le chat")}
          </Button>
        </div>
        {!h?.installed && (
          <p role="alert">
            {t(
              "Start Ollama and install the model",
              "Démarrez Ollama et installez le modèle",
            )}{" "}
            · ollama pull {h?.model}
          </p>
        )}
        {c.history.map((m) => (
          <article key={m.plan.id} className="stack">
            <strong>{m.plan.question}</strong>
            <pre>{m.answer}</pre>
            {m.citations.map((k) => (
              <small key={k}>
                {k} · {m.plan.context[k]}
              </small>
            ))}
            <small>{m.ms} ms</small>
            <Inspector p={m.plan} t={t} sent />
          </article>
        ))}
        <small>
          {t(
            "Each question uses the approved text. Check answers against the sources.",
            "Chaque question utilise le texte approuvé. Vérifiez les réponses avec les sources.",
          )}
        </small>
        <div className="row">
          {[
            t("Summarize the document.", "Résume le document."),
            t("List the main points.", "Liste les points clés."),
          ].map((q) => (
            <Button key={q} variant="outline" onClick={() => change(q)}>
              {q}
            </Button>
          ))}
        </div>
        <textarea
          rows={3}
          maxLength={800}
          value={value}
          onChange={(e) => change(e.target.value)}
          aria-label="Question"
          placeholder={t("Ask about the document…", "Posez une question…")}
        />
        {plan && (
          <>
            {plan.changed && (
              <strong role="status">
                {t("Confirm masked wording", "Confirmez le texte masqué")}
              </strong>
            )}
            <pre>{plan.question}</pre>
            <small>
              {Object.keys(plan.context).length} / {plan.total}{" "}
              {t("excerpts included", "extraits inclus")}
            </small>
            <Inspector
              key={plan.id}
              t={t}
              p={plan}
              expanded={draft?.inspected}
            />
          </>
        )}
        <div className="row">
          <Button
            disabled={!value.trim() || !h?.installed}
            onClick={() => sendLocally(false)}
          >
            <Send />
            {plan?.changed
              ? t("Send masked question", "Envoyer la question masquée")
              : t("Send locally", "Envoyer en local")}
          </Button>
          {!plan && (
            <Button
              variant="outline"
              disabled={!value.trim() || !h?.installed}
              onClick={() => sendLocally(true)}
            >
              {t("Preview request", "Aperçu de la requête")}
            </Button>
          )}
        </div>
      </section>
    </div>
  );
}
type Report = {
  state: string;
  model: string | null;
  checkpoint?: string;
  detected: number;
  selected: number;
  types: Record<string, number>;
  flags: number;
  dismissed: number;
  approved_at: string | null;
  messages: number;
};
export function Reports({ t }: { t: Translator }) {
  const { data: r, error } = useQuery({
    queryKey: ["reports"],
    queryFn: () => api<Report>("reports/current"),
    gcTime: 0,
  });
  if (!r)
    return (
      <p>
        {error
          ? t("Session unavailable", "Session indisponible")
          : t("Loading…", "Chargement…")}
      </p>
    );
  const states: Record<string, string> = {
    empty: t("Empty", "Vide"),
    imported: t("Imported", "Importé"),
    review: t("In review", "En révision"),
    checked: t("Checked", "Vérifié"),
    approved: t("Approved", "Approuvé"),
  };
  return (
    <section className="card stack">
      <h2>{t("Session report", "Rapport de session")}</h2>
      <table>
        <tbody>
          {[
            [t("Status", "État"), states[r.state]],
            ["NER", r.model],
            ["SHA-256", r.checkpoint?.slice(0, 16)],
            [t("Detected", "Détectées"), r.detected],
            [t("Selected", "Sélectionnées"), r.selected],
            ...Object.entries(r.types),
            [t("Residual flags", "Résidus"), r.flags],
            [
              t("False positives confirmed", "Faux positifs confirmés"),
              r.dismissed,
            ],
            [t("Approved at", "Approbation"), r.approved_at],
            ["Messages", r.messages],
          ].map(([k, v]) => (
            <tr key={k}>
              <th>{k}</th>
              <td>{v ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <Button asChild>
        <a download href="/api/v1/reports/current/export?format=json">
          {t("Download", "Télécharger")} report.json
        </a>
      </Button>
    </section>
  );
}
