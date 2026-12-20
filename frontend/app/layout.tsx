import type { Metadata, Viewport } from "next";
import "@fontsource-variable/inter";
import "./globals.css";
import { Providers } from "@/components/Providers";

export const metadata: Metadata = {
  title: "RERA Auditor AI — Building Plan Compliance Intelligence",
  description:
    "Automated building-plan auditing, CAD/BIM analysis and regulatory compliance checking for Indian building rules.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f7f8fa" },
    { media: "(prefers-color-scheme: dark)", color: "#0d0f14" },
  ],
};

/**
 * Applies the persisted theme before first paint so there is no light/dark flash.
 * Reads the same localStorage key the Zustand store persists to.
 */
const themeBootstrap = `(function(){try{var s=JSON.parse(localStorage.getItem('rera-auditor-storage')||'{}');var t=s&&s.state&&s.state.theme;if(t==='dark'){document.documentElement.classList.add('dark');}}catch(e){}})();`;

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeBootstrap }} />
      </head>
      <body className="min-h-screen antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
