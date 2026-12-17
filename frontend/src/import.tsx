import examples from "./examples.json";
import { useRef, useState } from "react";
import {
  Upload,
  Files,
  TextCursorInput,
  FileText,
  ArrowUpRight,
  LockKeyhole,
} from "lucide-react";
import { Button } from "./components/ui/button";
import type { Health } from "./api";
export function Import({
  t,
  h,
  load,
}: {
  t: Translator;
  h: Health;
  load: (v: string | File | File[]) => void;
}) {
  const [paste, set] = useState(false),
    [value, edit] = useState(""),
    [over, drag] = useState(false);
  const pick = useRef<HTMLInputElement>(null);
  return (
    <>
      <h2>{t("Add a document", "Ajouter un document")}</h2>
      <p>
        {t(
          "Find personal data and review each change before sharing.",
          "Détectez les données personnelles et vérifiez chaque modification avant le partage.",
        )}
      </p>
      <section className="card import">
        <div className="row tabs">
          {[<Files />, <TextCursorInput />].map((icon, i) => (
            <button
              key={i}
              aria-pressed={paste === !!i}
              onClick={() => set(!!i)}
            >
              {icon}
              {i
                ? t("Paste text", "Coller du texte")
                : t("Upload file", "Importer un fichier")}
            </button>
          ))}
        </div>
        {paste ? (
          <div className="stack">
            <textarea
              aria-label={t("Document text", "Texte du document")}
              rows={9}
              value={value}
              placeholder={t(
                "Paste your document here…",
                "Collez votre texte ici…",
              )}
              onChange={(e) => edit(e.target.value)}
            />
            <div className="spread">
              <small>
                {Array.from(value).length} / {h.limit}
              </small>
              <Button
                disabled={!value.trim() || Array.from(value).length > h.limit}
                onClick={() => load(value)}
              >
                {t("Import text", "Importer le texte")}
              </Button>
            </div>
          </div>
        ) : (
          <div
            className={"drop " + (over ? "over" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              drag(true);
            }}
            onDragLeave={() => drag(false)}
            onDrop={(e) => {
              e.preventDefault();
              drag(false);
              const files = Array.from(e.dataTransfer.files);
              if (files.length) load(files);
            }}
          >
            <div className="stamp">
              <Upload />
            </div>
            <h3>{t("Drop a file here", "Déposez un fichier ici")}</h3>
            <p>
              {t("Text-based PDF or UTF-8 TXT", "PDF texte ou TXT UTF-8")} ·{" "}
              {h.size / 1048576} MB{" "}
              {t("total · up to 4 files", "au total · 4 fichiers maximum")} ·{" "}
              {h.pages} pages
            </p>
            <Button onClick={() => pick.current?.click()}>
              {t("Choose file", "Choisir un fichier")}
            </Button>
            <input
              hidden
              type="file"
              multiple
              ref={pick}
              accept=".txt,.pdf"
              onChange={(e) => {
                const files = Array.from(e.target.files ?? []);
                if (files.length) load(files);
                e.target.value = "";
              }}
            />
            <small>
              {h.limit.toLocaleString()}{" "}
              {t("characters maximum", "caractères maximum")}
            </small>
          </div>
        )}
        <div className="row note">
          <LockKeyhole />
          {t(
            "Processed locally. Always check for missed details.",
            "Traitement local. Vérifiez toujours les éventuels oublis.",
          )}
        </div>
      </section>
      <h3>{t("Try a fictional example", "Essayer un exemple fictif")}</h3>
      <div className="grid2">
        {["en", "fr"].map((l, i) => (
          <button
            className="sample"
            key={l}
            onClick={() =>
              load(
                new File(
                  [
                    i
                      ? "Dossier de Léa Mirabel. Contact : lea@example.org. Référence ID-842716.\nLa réunion aura lieu mardi à 14 h."
                      : "Support request from Nora Bellwood. Email nora@example.org. Reference ID-246810.\nThe workshop starts on Friday at noon.",
                  ],
                  l + ".txt",
                  { type: "text/plain" },
                ),
              )
            }
          >
            <FileText />
            <span>
              {i
                ? t("Meeting notice", "Avis de réunion")
                : t("Support request", "Demande d’assistance")}
              <small>{i ? "Français" : "English"} · TXT</small>
            </span>
            <ArrowUpRight />
          </button>
        ))}
      </div>
      <details className="stack">
        <summary>
          {t("More fictional examples", "Autres exemples fictifs")}
        </summary>
        <div className="grid2">
          {examples.map((x) => (
            <button
              className="sample"
              key={x.path}
              onClick={() =>
                load(
                  new File([x.text], x.path.split("/").pop()!, {
                    type: "text/plain",
                  }),
                )
              }
            >
              <FileText />
              <span>
                {t(x.en, x.fr)}
                <small>{x.lang === "fr" ? "Français" : "English"} · TXT</small>
              </span>
              <ArrowUpRight />
            </button>
          ))}
        </div>
      </details>
    </>
  );
}
declare global {
  type Translator = (en: string, fr: string) => string;
}
