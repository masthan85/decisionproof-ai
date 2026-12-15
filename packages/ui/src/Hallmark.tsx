/** The DecisionProof hallmark: a shield-like assay mark holding a tick. Original drawing. */
export default function Hallmark({ size = 26 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 26 26" aria-hidden="true">
      <path d="M13 2 L23 6 V13 C23 19 18.5 23 13 24.5 C7.5 23 3 19 3 13 V6 Z" fill="none" stroke="currentColor" strokeWidth="2" />
      <path d="M8.5 13.2 L11.8 16.4 L17.8 9.6" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
