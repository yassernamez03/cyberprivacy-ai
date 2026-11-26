import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Download,
  FileText,
  Plus,
  ScanText,
  ShieldCheck,
} from "lucide-react";
import { api, slice, type Doc, type Span } from "./api";
import { Button } from "./components/ui/button";

export type Common = {
  t: Translator;
  run: (fn: () => Promise<void>) => Promise<void>;
};
const types = ["PERSON", "EMAIL", "PHONE", "ADDRESS", "IDENTIFIER"];
function Marks({ text, rows }: { text: string; rows: Span[] }) {
  const points = [
    ...new Set([
      0,
      Array.from(text).length,
      ...rows.flatMap((x) => [x.start, x.end]),
    ]),
  ].sort((a, b) => a - b);
  const chars = Array.from(text);
  return points.slice(1).map((b, i) => {
    const a = points[i],
      value = chars.slice(a, b).join("");
    const span = rows.find(
      (x) => x.start <= a && b <= x.end && x.decision !== "rejected",
    );
    return span ? (
      <mark
        key={a}
        title={span.type}
        onClick={() => {
          const el = document.getElementById(span.id);
          el?.scrollIntoView({ block: "center" });
          el?.focus();
        }}
      >
        {value}
      </mark>
    ) : (
      value
    );
  });
}
export function Review({
  t,
  d,
  run,
  save,
  change,
  ready,
}: Common & {
  d: Doc;
  save: (d: Doc) => void;
  change: () => void;
  ready: boolean;
}) {
  const [rows, set] = useState(d.candidates),
    [dirty, edit] = useState(false),
    [search, filter] = useState(""),
    [kind, choose] = useState(""),
    [dismiss, ack] = useState<string[]>([]),
    [pane, show] = useState(false);
  const original = useRef<HTMLPreElement>(null);
  const chars = Array.from(d.text);
  const selected = rows.filter((x) => x.decision === "accepted"),
    pending = rows.filter((x) => x.decision === "pending");
  const confirmed = d.state === "approved" && !dirty,
    checked = d.state === "checked" && !dirty;
  const path = "documents/" + d.id + "/";
  const call = (action: string, extra = {}) =>
    run(async () =>
      save(
        await api<Doc>(
          path + action,
          { revision: d.revision, ...extra },
          action === "review" ? "PUT" : "POST",
        ),
      ),
    );
  function apply(items: Span[]) {
    set(items);
    edit(true);
  }
  function update(x: Span, y: Partial<Span>) {
    apply(rows.map((v) => (v === x ? { ...x, ...y } : v)));
  }
  function add() {
    const sel = window.getSelection();
    let start = 0,
      end = 1;
    if (
      sel?.rangeCount &&
      !sel.isCollapsed &&
      original.current?.contains(sel.getRangeAt(0).commonAncestorContainer)
    ) {
      const range = sel.getRangeAt(0).cloneRange();
      range.selectNodeContents(original.current);
      range.setEnd(
        sel.getRangeAt(0).startContainer,
        sel.getRangeAt(0).startOffset,
      );
      start = Array.from(range.toString()).length;
      end = start + Array.from(sel.toString()).length;
    }
    const id = "new-" + crypto.randomUUID();
    filter("");
    choose("");
    apply([
      ...rows,
      {
        id,
        type: "PERSON",
        source: "manual",
        score: null,
        start,
        end,
        decision: "accepted",
      },
    ]);
    requestAnimationFrame(() => document.getElementById(id)?.focus());
  }
  function bulk(decision: string) {
    if (
      window.confirm(
        t(
          "Apply to all pending suggestions?",
          "Appliquer à toutes les suggestions en attente ?",
        ),
      )
    )
      apply(
        rows.map((x) => (x.decision === "pending" ? { ...x, decision } : x)),
      );
  }
  const visible = rows.filter(
    (x) =>
      (!kind || x.type === kind) &&
      chars
        .slice(x.start, x.end)
        .join("")
        .toLowerCase()
        .includes(search.toLowerCase()),
  );
  return (
    <div className="stack">
      <div className="spread">
        <div className="row">
          <FileText />
          <strong>{d.name}</strong>
          <small>
            {chars.length} {t("characters", "caractères")}
          </small>
        </div>
        <Button variant="outline" onClick={change}>
          {t("Change document", "Changer de document")}
        </Button>
      </div>
      {!ready && (
        <div className="warning">
          {t(
            "NER unavailable. Run the training steps in README.",
            "NER indisponible. Suivez les instructions d’entraînement du README.",
          )}
        </div>
      )}
      {d.state === "imported" ? (
        <>
          <pre className="card">{d.text}</pre>
          <Button disabled={!ready} onClick={() => call("scan")}>
            <ScanText />
            {t("Scan document", "Analyser le document")}
          </Button>
        </>
      ) : (
        <>
          <div className="stats">
            {[
              t("Detected", "Détectées"),
              t("Selected", "Sélectionnées"),
              t("Pending / residual", "En attente / résidus"),
            ].map((label, i) => (
              <div key={label}>
                <small>{label}</small>
                <strong>
                  {
                    [
                      d.detected,
                      selected.length,
                      pending.length + " / " + (dirty ? "–" : d.flags.length),
                    ][i]
                  }
                </strong>
              </div>
            ))}
          </div>
          <div className="mobile tabs">
            <button aria-pressed={!pane} onClick={() => show(false)}>
              Original
            </button>
            <button aria-pressed={pane} onClick={() => show(true)}>
              {t("Masked", "Masqué")}
            </button>
          </div>
          <div className="grid2 panes">
            <section className={"card " + (pane ? "hide" : "")}>
              <h3>Original</h3>
              <pre ref={original}>
                <Marks text={d.text} rows={d.candidates} />
              </pre>
            </section>
            <section className={"card " + (!pane ? "hide" : "")}>
              <h3>
                {pending.length && !d.conflicts.length
                  ? t("Proposed masks", "Masques proposés")
                  : t("Masked preview", "Aperçu masqué")}
              </h3>
              {!!d.conflicts.length && (
                <p role="alert">
                  {t(
                    "Resolve overlaps below. Only accepted masks appear here.",
                    "Résolvez les chevauchements. Seuls les masques acceptés apparaissent ici.",
                  )}
                </p>
              )}
              {dirty ? (
                <p>
                  {t(
                    "Save edits to refresh both panes.",
                    "Enregistrez pour actualiser les deux volets.",
                  )}
                </p>
              ) : (
                <pre>
                  {d.masked
                    .split(
                      /(\[(?:PERSON|EMAIL|PHONE|ADDRESS|IDENTIFIER)_\d+\])/g,
                    )
                    .map((v, i) => (i % 2 ? <mark key={i}>{v}</mark> : v))}
                </pre>
              )}
            </section>
          </div>
          <div className="spread">
            <h3>{t("Review entities", "Vérifier les entités")}</h3>
            <div className="row">
              <Button variant="outline" onClick={() => call("scan")}>
                {t("Rescan", "Réanalyser")}
              </Button>
              <Button
                variant="secondary"
                onMouseDown={(e) => e.preventDefault()}
                onClick={add}
              >
                <Plus />
                {t("Add selection", "Ajouter la sélection")}
              </Button>
            </div>
          </div>
          <small>
            {t(
              "Select text above or enter offsets [start, end). Scores are uncalibrated.",
              "Sélectionnez le texte ou indiquez les positions [début, fin). Scores non calibrés.",
            )}
          </small>
          <div className="row">
            <input
              aria-label={t("Search", "Rechercher")}
              placeholder={t("Search", "Rechercher")}
              value={search}
              onChange={(e) => filter(e.target.value)}
            />
            <select
              aria-label="Type"
              value={kind}
              onChange={(e) => choose(e.target.value)}
            >
              <option value="">{t("All types", "Tous les types")}</option>
              {types.map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
            <Button
              variant="outline"
              disabled={!pending.length}
              onClick={() => bulk("accepted")}
            >
              {t("Accept pending", "Accepter les suggestions")}
            </Button>
            <Button
              variant="outline"
              disabled={!pending.length}
              onClick={() => bulk("rejected")}
            >
              {t("Reject pending", "Rejeter les suggestions")}
            </Button>
          </div>
          <div>
            {visible.map((x) => (
              <div key={x.id} className="entity" id={x.id} tabIndex={-1}>
                <div>
                  <strong>{chars.slice(x.start, x.end).join("")}</strong>
                  <small>
                    {
                      (
                        {
                          rule: t("Rule", "Règle"),
                          manual: t("Manual", "Manuel"),
                          ner: "NER",
                          merged: t("NER + rule", "NER + règle"),
                        } as Record<string, string>
                      )[x.source]
                    }{" "}
                    {x.score?.toFixed(3)}{" "}
                    {d.conflicts.includes(x.id) &&
                      t("Overlap", "Chevauchement")}
                  </small>
                </div>
                <select
                  aria-label="Type"
                  value={x.type}
                  onChange={(e) => update(x, { type: e.target.value })}
                >
                  {types.map((k) => (
                    <option key={k}>{k}</option>
                  ))}
                </select>
                {(["start", "end"] as const).map((key) => (
                  <label key={key}>
                    <small>
                      {key === "start" ? t("Start", "Début") : t("End", "Fin")}
                    </small>
                    <input
                      type="number"
                      min={0}
                      max={chars.length}
                      value={x[key]}
                      onChange={(e) =>
                        update(x, { [key]: Number(e.target.value) })
                      }
                    />
                  </label>
                ))}
                <select
                  aria-label={t("Decision", "Décision")}
                  value={x.decision}
                  onChange={(e) => update(x, { decision: e.target.value })}
                >
                  <option value="pending">{t("Pending", "En attente")}</option>
                  <option value="accepted">{t("Mask", "Masquer")}</option>
                  <option value="rejected">{t("Keep", "Garder")}</option>
                </select>
              </div>
            ))}
          </div>
          {checked && (
            <div className="card stack">
              <strong>
                {t("Residual flags", "Alertes résiduelles")} · {d.flags.length}
              </strong>
              {d.flags.map((f) => (
                <label key={f.id}>
                  <input
                    type="checkbox"
                    disabled={f.source === "repeat"}
                    checked={dismiss.includes(f.id)}
                    onChange={(e) =>
                      ack(
                        e.target.checked
                          ? [...dismiss, f.id]
                          : dismiss.filter((x) => x !== f.id),
                      )
                    }
                  />{" "}
                  {f.type} [{f.start},{f.end}) “
                  {slice(d.masked, f.start, f.end)}” ·{" "}
                  {f.source === "repeat"
                    ? t("Mask this repeated value", "Masquez cette répétition")
                    : t(
                        "I verified this is a false positive",
                        "Je confirme un faux positif",
                      )}
                </label>
              ))}
            </div>
          )}
          <div className="spread bar">
            <small>
              {confirmed
                ? t("Approved", "Approuvé")
                : t(
                    "Check for missed values. Masking can fail.",
                    "Vérifiez les oublis. Le masquage peut échouer.",
                  )}
            </small>
            <div className="row">
              {dirty ? (
                <Button
                  onClick={() =>
                    call("review", {
                      edits: rows.map(({ id, type, start, end, decision }) => ({
                        id: id.startsWith("new-") ? null : id,
                        type,
                        start,
                        end,
                        decision,
                      })),
                    })
                  }
                >
                  {t("Save review", "Enregistrer")}
                </Button>
              ) : confirmed ? (
                <Button asChild>
                  <Link to="/chat">
                    {t("Open chat", "Ouvrir le chat")}
                    <ArrowRight />
                  </Link>
                </Button>
              ) : checked ? (
                <Button
                  disabled={dismiss.length !== d.flags.length}
                  onClick={() => call("approve", { false_positives: dismiss })}
                >
                  <ShieldCheck />
                  {t("Approve reviewed text", "Approuver le texte vérifié")}
                </Button>
              ) : (
                <Button
                  disabled={!!pending.length || !!d.conflicts.length}
                  onClick={() => call("residual-check")}
                >
                  {t("Run residual check", "Vérifier les résidus")}
                </Button>
              )}
              {confirmed ? (
                <Button variant="outline" asChild>
                  <a
                    href={
                      "/api/v1/" +
                      path +
                      "export?format=txt&revision=" +
                      d.revision
                    }
                    download
                  >
                    <Download /> TXT
                  </a>
                </Button>
              ) : (
                <Button variant="outline" disabled>
                  <Download /> TXT
                </Button>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
