import { useState } from "react";
import {
  BarChart,
  Bar,
  Legend,
  XAxis,
  YAxis,
  ResponsiveContainer,
  CartesianGrid,
  Tooltip,
  LineChart,
  Line,
} from "recharts";
import { useQuery } from "@tanstack/react-query";
import { Button } from "./components/ui/button";
import { api } from "./api";
type Metric = {
  precision: number;
  recall: number;
  f1: number;
  support: number;
};
type Result = {
  micro: Metric;
  classes: Record<string, Metric>;
  languages: Record<string, Metric>;
  matrix: Record<string, Record<string, number>>;
  leakage: {
    missed: number;
    total: number;
    documents: number;
    rows: number;
    values: number;
    false_discovery: number;
  };
  examples: { id: string; gold: string; predicted: string; excerpt: string }[];
};
type Ner = {
  date: string;
  manifest: {
    source: string;
    revision: string;
    splits: Record<string, { rows: number }>;
  };
  selection: {
    winner: string;
    base: string;
    config: { encoder?: string };
    device: string;
    threshold: number;
    review: number;
    runs: Record<
      string,
      { seconds: number; curve: (Metric & { threshold: number; f2: number })[] }
    >;
  };
  results: Record<string, Result>;
  residual: {
    fully_flagged?: number;
    exposed_spans?: number;
    any_overlap?: number;
    leaky_documents_flagged: number;
    leaky_documents: number;
    flagged: number;
    planted: { text: string; flags: unknown[] }[];
  };
};
type Prompt = {
  date: string;
  status: { model: string };
  winner: string;
  metrics: Record<
    string,
    Record<
      string,
      {
        n: number;
        accuracy: number;
        grounded: number;
        abstention: number;
        language: number;
        withheld: number;
        invalid_citations: number;
        wrong_day: number;
        mean_ms: number;
      }
    >
  >;
  rows: {
    variant: string;
    split: string;
    id: string;
    question: string;
    expected: string;
    answer?: string;
    blocked?: string;
    correct: boolean;
    ms: number;
  }[];
};
const pct = (v: number) => (100 * v).toFixed(1) + "%";
const chartColors = ["var(--chart-precision)", "var(--amber)", "var(--forest)"];
const axisColor = "var(--muted)";
const tooltipStyle = {
  backgroundColor: "var(--card)",
  borderColor: "var(--line)",
  color: "var(--ink)",
};
function Table({ lines }: { lines: (string | number)[][] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {lines[0].map((v) => (
              <th key={v}>{v}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {lines.slice(1).map((row, i) => (
            <tr key={i}>
              {row.map((v, j) => (
                <td key={j}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Detector({ n, t }: { n: Ner; t: Translator }) {
  const [model, set] = useState("hybrid");
  const r = n.results[model],
    l = r.leakage,
    s = n.selection;
  const runs = Object.entries(n.results).map(([name, x]) => ({
    name,
    ...x.micro,
  }));
  const curve = s.runs[model] || s.runs[s.winner];
  const names = [t("Precision", "Précision"), t("Recall", "Rappel"), "F1"];
  const metrics = (items: Record<string, Metric>) => [
    ["", ...names, "N"],
    ...Object.entries(items).map(([k, v]) => [
      k,
      pct(v.precision),
      pct(v.recall),
      pct(v.f1),
      v.support,
    ]),
  ];
  return (
    <>
      <section className="card stack">
        <h3>{t("Exact spans · test set", "Segments exacts · test")}</h3>
        <p>
          {n.manifest.source} ·{" "}
          {Object.entries(n.manifest.splits)
            .map(
              ([k, v]) =>
                (k === "train" ? t("train", "entraînement") : k) + " " + v.rows,
            )
            .join(" / ")}
        </p>
        <small>
          {n.manifest.revision}
          <br />
          {s.base} · {s.device} · {new Date(n.date).toLocaleString()}
        </small>
        <p>
          A · {t("Frozen encoder", "Encodeur gelé")} (
          {Math.round(s.runs.A.seconds)} s) · B ·{" "}
          {s.config.encoder === "full"
            ? t("Fully fine-tuned", "Ajustement complet")
            : t("Last block tuned", "Dernier bloc ajusté")}{" "}
          ({Math.round(s.runs.B.seconds)} s)
        </p>
        <div className="plot">
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={runs}>
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="name" stroke={axisColor} />
              <YAxis domain={[0, 1]} width={36} stroke={axisColor} />
              <Legend />
              <Tooltip contentStyle={tooltipStyle} />
              {["precision", "recall", "f1"].map((k, i) => (
                <Bar
                  isAnimationActive={false}
                  key={k}
                  dataKey={k}
                  name={names[i]}
                  fill={chartColors[i]}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
        <Table
          lines={metrics(
            Object.fromEntries(
              Object.entries(n.results).map(([k, v]) => [k, v.micro]),
            ),
          )}
        />
      </section>
      <section className="card stack">
        <div className="spread">
          <h3>{t("Errors and coverage", "Erreurs et couverture")}</h3>
          <select
            aria-label={t("Model", "Modèle")}
            value={model}
            onChange={(e) => set(e.target.value)}
          >
            {Object.keys(n.results).map((k) => (
              <option key={k} value={k}>
                {k === "rules"
                  ? t("Rules", "Règles")
                  : k === "hybrid"
                    ? t("Hybrid", "Hybride")
                    : k}
              </option>
            ))}
          </select>
        </div>
        <Table lines={metrics({ ...r.classes, ...r.languages })} />
        <p>
          {t("Uncovered spans", "Segments non couverts")} · {l.missed}/{l.total}{" "}
          ({pct(l.missed / l.total)}) · {l.documents}/{l.rows} documents
        </p>
        <p>
          {t("Values remaining", "Valeurs restantes")} · {l.values} ·{" "}
          {t("False discovery rate", "Taux de fausses découvertes")} ·{" "}
          {pct(l.false_discovery)}
        </p>
        <h3>
          {t(
            "Gold rows × predicted columns",
            "Lignes réelles × colonnes prédites",
          )}
        </h3>
        <Table
          lines={[
            [t("Class", "Classe"), ...Object.keys(r.matrix)],
            ...Object.entries(r.matrix).map(([k, v]) => [
              k,
              ...Object.values(v),
            ]),
          ]}
        />
        <details>
          <summary>
            {t("Public error examples", "Erreurs sur données publiques")}
          </summary>
          {r.examples.map((x, i) => (
            <article key={i}>
              <strong>
                {x.id} · {x.gold} → {x.predicted}
              </strong>
              <p>{x.excerpt}</p>
            </article>
          ))}
        </details>
      </section>
      <section className="card stack">
        <h3>
          {t("Validation thresholds", "Seuils de validation")} ·{" "}
          {s.runs[model] ? model : s.winner}
        </h3>
        <p>
          {t(
            "Selected by maximum F2 to favor recall",
            "Sélection par F2 maximal pour privilégier le rappel",
          )}{" "}
          · {s.winner} @ {s.threshold} · {t("Residual", "Résidus")} @ {s.review}
        </p>
        <div className="plot">
          <ResponsiveContainer width="100%" height={230}>
            <LineChart data={curve.curve}>
              <XAxis dataKey="threshold" stroke={axisColor} />
              <YAxis domain={[0, 1]} width={36} stroke={axisColor} />
              <Tooltip contentStyle={tooltipStyle} />
              <Legend />
              {["precision", "recall", "f2"].map((k, i) => (
                <Line
                  isAnimationActive={false}
                  key={k}
                  dataKey={k}
                  name={i === 2 ? "F2" : names[i]}
                  stroke={chartColors[i]}
                  strokeWidth={2}
                  strokeDasharray={i === 0 ? "5 3" : undefined}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
        <Table
          lines={[
            [t("Threshold", "Seuil"), names[0], names[1], "F2"],
            ...curve.curve.map((v) => [
              v.threshold,
              pct(v.precision),
              pct(v.recall),
              pct(v.f2),
            ]),
          ]}
        />
        <p>
          {t(
            "Hybrid · leaking documents flagged",
            "Hybride · documents avec fuite signalés",
          )}{" "}
          {n.residual.leaky_documents_flagged}/{n.residual.leaky_documents} ·{" "}
          {t("Planted cases flagged", "Cas injectés signalés")}{" "}
          {n.residual.planted.filter((p) => p.flags.length).length}/
          {n.residual.planted.length}
        </p>
        {n.residual.exposed_spans !== undefined && (
          <p>
            {t(
              "Missed spans fully flagged on rescan",
              "Segments manqués entièrement signalés au second passage",
            )}{" "}
            · {n.residual.fully_flagged}/{n.residual.exposed_spans} ·{" "}
            {t("Any overlap", "Au moins un caractère signalé")} ·{" "}
            {n.residual.any_overlap}/{n.residual.exposed_spans}
          </p>
        )}
        <small>
          {t(
            "Synthetic benchmark. Unmapped labels and indirect identifiers can be missed.",
            "Évaluation synthétique. Des catégories exclues ou des identifiants indirects peuvent échapper à la détection.",
          )}
        </small>
      </section>
    </>
  );
}
function Prompts({ p, t }: { p: Prompt; t: Translator }) {
  return (
    <section className="card stack">
      <h3>
        {p.status.model} · {t("Validation choice", "Choix sur validation")}{" "}
        {p.winner}
      </h3>
      <small>{p.date}</small>
      <p>
        {t(
          "A · concise. B · explicit evidence and abstention instructions. Small fictional sample, heuristic checks only.",
          "A · consigne courte. B · preuves et abstention explicites. Petit échantillon fictif, contrôles heuristiques.",
        )}
      </p>
      {Object.entries(p.metrics).map(([k, set]) => (
        <div key={k}>
          <strong>{k}</strong>
          <Table
            lines={[
              [
                t("Prompt", "Consigne"),
                "N",
                t("Correct", "Exact"),
                t("Grounded", "Justifié"),
                t("Abstention", "Abstention"),
                t("Language", "Langue"),
                t("Withheld", "Bloqué"),
                t("Bad citations", "Citations invalides"),
                "ms",
              ],
              ...Object.entries(set).map(([v, m]) => [
                v,
                m.n,
                pct(m.accuracy),
                pct(m.grounded),
                pct(m.abstention),
                pct(m.language),
                m.withheld,
                m.invalid_citations,
                m.mean_ms,
              ]),
            ]}
          />
        </div>
      ))}
      {p.rows.map((x) => (
        <details key={x.id + x.variant}>
          <summary>
            {x.variant} · {x.id} · {x.question} · {x.correct ? "✓" : "×"}
          </summary>
          <p>
            {x.answer || x.blocked} · {x.ms} ms
          </p>
          <small>
            {t("Expected", "Attendu")} · {x.expected || "∅"}
          </small>
        </details>
      ))}
    </section>
  );
}
export function Evaluation({ t }: { t: Translator }) {
  const [tab, set] = useState(false);
  const url = "evaluation" + (tab ? "/prompts" : "");
  const { data, error, isPending } = useQuery({
    queryKey: [url],
    queryFn: () => api<Ner | Prompt | null>(url),
  });
  return (
    <div className="stack">
      <div className="spread">
        <div className="tabs row">
          <button aria-pressed={!tab} onClick={() => set(false)}>
            NER
          </button>
          <button aria-pressed={tab} onClick={() => set(true)}>
            {t("Prompts", "Consignes")}
          </button>
        </div>
        {data && (
          <Button variant="outline" asChild>
            <a
              download={tab ? "prompts.json" : "ner.json"}
              href={"/api/v1/" + url}
            >
              JSON ↓
            </a>
          </Button>
        )}
      </div>
      {isPending ? (
        t("Loading…", "Chargement…")
      ) : error ? (
        t("Unable to read results", "Lecture impossible")
      ) : !data ? (
        <section className="card">
          <h3>{t("Evaluation required", "Évaluation requise")}</h3>
          <code>python -m ml.release {tab ? "prompts" : "evaluate"}</code>
        </section>
      ) : "results" in data ? (
        <Detector t={t} n={data} />
      ) : (
        <Prompts t={t} p={data} />
      )}
    </div>
  );
}
