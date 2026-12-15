import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "DecisionProof AI",
  description: "Evidence-backed supplier decisions: every figure cited, every unknown kept unknown.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en-GB" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: "try{var t=localStorage.getItem('dp-theme');if(t&&t!=='system')document.documentElement.dataset.theme=t}catch(e){}" }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
