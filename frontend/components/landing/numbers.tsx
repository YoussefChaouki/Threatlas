import { Section } from "./section-shell";
import { cn } from "@/lib/cn";

interface Metric {
  label: string;
  value: string;
  unit?: string;
  desc: string;
  tone?: "default" | "accent" | "crit";
}

// Source: docs/EVAL_RESULTS.md (June 2026, live GPT-4o, 5 architectures).
const METRICS: Metric[] = [
  {
    label: "Surface coverage",
    value: "80",
    unit: "%",
    tone: "accent",
    desc: "Expected threat surfaces found across 5 reference architectures.",
  },
  {
    label: "Δ vs single-prompt",
    value: "+53",
    unit: "pts",
    tone: "accent",
    desc: "Surface coverage of the multi-agent loop vs. a one-shot prompt baseline (26.7%).",
  },
  {
    label: "OWASP coverage",
    value: "80",
    unit: "%",
    desc: "Expected OWASP categories found. The one-shot baseline, asked to list them, reaches 93%.",
  },
  {
    label: "P50 latency",
    value: "~75",
    unit: "s",
    desc: "Per report, one to two research passes.",
  },
];

const OWASP = [
  { id: "LLM01", name: "prompt injection" },
  { id: "LLM02", name: "sensitive info" },
  { id: "LLM03", name: "excessive agency" },
  { id: "LLM04", name: "supply chain" },
  { id: "LLM05", name: "data poisoning" },
  { id: "LLM06", name: "unbounded use" },
  { id: "LLM07", name: "misinformation" },
  { id: "LLM08", name: "hidden context" },
  { id: "LLM09", name: "vector weakness" },
  { id: "LLM10", name: "improper output" },
];

export function Numbers() {
  return (
    <Section
      id="metrics"
      num="04"
      title="Numbers that matter"
      meta="measured june 2026 · 5 architectures"
    >
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border-t border-l border-border">
        {METRICS.map((m) => (
          <div
            key={m.label}
            className="p-ds-6 border-r border-b border-border bg-bg-card flex flex-col gap-ds-2"
          >
            <span className="text-[10px] uppercase tracking-[0.16em] text-fg-faint">
              {m.label}
            </span>
            <span
              className={cn(
                "text-[44px] font-medium leading-none tracking-[-0.02em] tabular",
                m.tone === "accent" && "text-accent",
                m.tone === "crit" && "text-sev-critical",
                !m.tone && "text-fg",
              )}
            >
              {m.value}
              {m.unit && <span className="text-[22px] text-fg-muted ml-1">{m.unit}</span>}
            </span>
            <span className="text-[11.5px] text-fg-muted leading-[1.55] mt-ds-2">
              {m.desc}
            </span>
          </div>
        ))}
      </div>

      <div className="h-ds-6" />

      <div className="border border-border bg-bg-card p-ds-6">
        <h3 className="m-0 mb-[6px] text-[14px] font-medium text-fg flex items-baseline gap-[14px]">
          OWASP LLM Top 10 · 2026
        </h3>
        <div className="text-[11.5px] text-fg-muted mb-ds-5 tracking-[0.04em]">
          The categories every report is scored against
        </div>
        <div className="grid grid-cols-5 lg:grid-cols-10 gap-[4px]">
          {OWASP.map((c) => (
            <div
              key={c.id}
              className="aspect-[1.2] border border-border flex flex-col justify-between p-[7px] text-[10px] text-accent"
            >
              <span className="font-semibold tracking-[0.04em]">{c.id}</span>
              <span className="text-[8.5px] tracking-[0.04em] leading-[1.2] text-fg-muted">
                {c.name}
              </span>
            </div>
          ))}
        </div>
      </div>
    </Section>
  );
}
