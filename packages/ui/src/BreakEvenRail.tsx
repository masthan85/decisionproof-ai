/**
 * The break-even rail: a line from zero to `max`, green where the incomplete supplier wins, red where its rival wins,
 * a mark at the threshold and a pin at the value being tested. Purely presentational; the caller supplies the numbers.
 */
export default function BreakEvenRail({ threshold, max, value, thresholdLabel, lowLabel, highLabel }: {
  threshold: number; max: number; value: number | null; thresholdLabel: string; lowLabel: string; highLabel: string;
}) {
  const pct = (v: number) => `${Math.min(100, Math.max(0, (v / max) * 100))}%`;
  return (
    <>
      <div className="rail-track" style={{ ["--split" as string]: pct(threshold) }} aria-hidden="true">
        <div className="rail-line" />
        <div className="rail-mark" style={{ left: pct(threshold) }}><span className="rail-mark-label">{thresholdLabel}</span></div>
        {value !== null && !Number.isNaN(value) && <div className="rail-pin" style={{ left: pct(value) }} />}
      </div>
      <div className="rail-scale" aria-hidden="true"><span>{lowLabel}</span><span>{highLabel}</span></div>
    </>
  );
}
