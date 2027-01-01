/**
 * Ranking crossover: total cost of each complete supplier against a range of values for one unknown cost.
 * Presentational only: every point is supplied by the engine. A table copy is rendered for screen readers.
 */
export type CrossoverPoint = { value: number; totals: Record<string, number>; recommended: string | null };

const PALETTE = ["var(--ink)", "var(--mark)", "var(--caution)", "var(--graphite)", "var(--proof)", "var(--hold)"];

export default function CrossoverChart({ points, focus, threshold, label, current, symbol = "£" }: {
  points: CrossoverPoint[]; focus: string; threshold: number; label: string; current?: number | null; symbol?: string;
}) {
  const money = (v: number) => symbol + Math.round(v).toLocaleString("en-GB");
  if (points.length < 2) return null;
  const W = 720, H = 300, L = 78, R = 120, T = 16, B = 44;
  const suppliers = Array.from(new Set(points.flatMap((p) => Object.keys(p.totals))));
  const xs = points.map((p) => p.value);
  const all = points.flatMap((p) => Object.values(p.totals));
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  const pad = (Math.max(...all) - Math.min(...all)) * 0.12 || 1000;
  const y0 = Math.min(...all) - pad, y1 = Math.max(...all) + pad;
  const sx = (v: number) => L + ((v - x0) / (x1 - x0)) * (W - L - R);
  const sy = (v: number) => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
  const ticks = 4;
  const ordered = [focus, ...suppliers.filter((s) => s !== focus)];
  return (
    <figure style={{ margin: 0 }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img"
        aria-label={`${label}: total cost of each supplier as ${focus}'s unknown cost changes. The lines cross at ${money(threshold)}.`}>
        {Array.from({ length: ticks + 1 }, (_, i) => y0 + ((y1 - y0) * i) / ticks).map((v) => (
          <g key={v}>
            <line x1={L} x2={W - R} y1={sy(v)} y2={sy(v)} stroke="var(--rule)" />
            <text x={L - 8} y={sy(v) + 4} textAnchor="end" fontSize="11" fill="var(--graphite)">{money(v)}</text>
          </g>
        ))}
        {[x0, threshold, x1].map((v) => (
          <text key={v} x={sx(v)} y={H - B + 18} textAnchor="middle" fontSize="11" fill="var(--graphite)">{money(v)}</text>
        ))}
        <text x={(L + W - R) / 2} y={H - 6} textAnchor="middle" fontSize="11" fill="var(--graphite)">{label}</text>
        <line x1={sx(threshold)} x2={sx(threshold)} y1={T} y2={H - B} stroke="var(--mark)" strokeDasharray="4 4" />
        {ordered.map((s, i) => {
          const pts = points.filter((p) => p.totals[s] !== undefined);
          const d = pts.map((p, j) => `${j ? "L" : "M"}${sx(p.value).toFixed(1)},${sy(p.totals[s]).toFixed(1)}`).join("");
          const last = pts[pts.length - 1];
          return (
            <g key={s}>
              <path d={d} fill="none" stroke={PALETTE[i % PALETTE.length]} strokeWidth={s === focus ? 3 : 2} />
              {last && <text x={W - R + 8} y={sy(last.totals[s]) + 4} fontSize="12" fill={PALETTE[i % PALETTE.length]}
                fontWeight={s === focus ? 650 : 500}>{s}</text>}
            </g>
          );
        })}
        {current !== null && current !== undefined && current >= x0 && current <= x1 && (
          <line x1={sx(current)} x2={sx(current)} y1={T} y2={H - B} stroke="var(--ink)" strokeWidth={1.5} />
        )}
      </svg>
      <div className="sr-only"><table>
        <caption>{label}</caption>
        <thead><tr><th>Value</th>{ordered.map((s) => <th key={s}>{s}</th>)}<th>Cheapest</th></tr></thead>
        <tbody>{points.map((p) => (
          <tr key={p.value}><td>{money(p.value)}</td>{ordered.map((s) => <td key={s}>{p.totals[s] !== undefined ? money(p.totals[s]) : ""}</td>)}
            <td>{p.recommended ?? "Tie or none"}</td></tr>))}</tbody>
      </table></div>
    </figure>
  );
}
