import type { Metadata } from "next";
import localFont from "next/font/local";
import type { ReactNode } from "react";
import Acknowledgements from "@/components/Acknowledgements";
import { acknowledgementGroups } from "@/lib/acknowledgements";
import site from "../site.config";
import "./globals.css";

// The fonts are files in this repository (with their licences beside them), so the site makes
// no request to a font service. Each one is exposed to CSS as a variable; src/styles/theme.css
// gives those variables their roles.
const fraunces = localFont({
  src: [
    { path: "./fonts/fraunces-latin-normal.woff2", weight: "100 900", style: "normal" },
    { path: "./fonts/fraunces-latin-italic.woff2", weight: "100 900", style: "italic" },
  ],
  variable: "--font-fraunces",
  display: "swap",
});

const cormorant = localFont({
  src: [
    { path: "./fonts/cormorant-garamond-latin-normal.woff2", weight: "300 700", style: "normal" },
    { path: "./fonts/cormorant-garamond-latin-italic.woff2", weight: "300 700", style: "italic" },
  ],
  variable: "--font-cormorant",
  display: "swap",
});

const plexMono = localFont({
  src: [
    { path: "./fonts/ibm-plex-mono-latin-400-normal.woff2", weight: "400", style: "normal" },
    { path: "./fonts/ibm-plex-mono-latin-400-italic.woff2", weight: "400", style: "italic" },
    { path: "./fonts/ibm-plex-mono-latin-600-normal.woff2", weight: "600", style: "normal" },
  ],
  variable: "--font-plex-mono",
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL(site.url),
  robots: site.noindex ? { index: false, follow: false } : undefined,
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${fraunces.variable} ${cormorant.variable} ${plexMono.variable}`}>
      <body>
        <main>{children}</main>
        <footer className="site-footer">
          <Acknowledgements groups={acknowledgementGroups} />
        </footer>
      </body>
    </html>
  );
}
