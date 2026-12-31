import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import { SiteHeader } from "@/components/site-header";
import { SiteFooter } from "@/components/site-footer";
import { VisitCounter } from "@/components/visit-counter";
import { site, asset } from "@/lib/site";
import "./globals.css";

const display = localFont({
  src: "../fonts/space-grotesk-latin-wght-normal.woff2",
  variable: "--font-display-face",
  weight: "300 700",
  display: "swap",
});
const body = localFont({
  src: "../fonts/plus-jakarta-sans-latin-wght-normal.woff2",
  variable: "--font-body",
  weight: "200 800",
  display: "swap",
});
const mono = localFont({
  src: "../fonts/jetbrains-mono-latin-wght-normal.woff2",
  variable: "--font-mono-face",
  weight: "100 800",
  display: "swap",
});
const tamil = localFont({
  src: [
    { path: "../fonts/noto-sans-tamil-tamil-400-normal.woff2", weight: "400" },
    { path: "../fonts/noto-sans-tamil-tamil-600-normal.woff2", weight: "600" },
  ],
  variable: "--font-tamil",
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL(site.url + "/"),
  title: { default: "Grandpa, a private AI assistant for Windows", template: "%s | Grandpa" },
  description: site.description,
  applicationName: "Grandpa",
  authors: [{ name: site.maker, url: site.makerUrl }],
  icons: { icon: asset("/favicon.png"), apple: asset("/favicon.png") },
  openGraph: {
    type: "website",
    siteName: "Grandpa",
    title: "Grandpa, a private AI assistant for Windows",
    description: site.description,
    images: [{ url: asset("/og.png"), width: 1200, height: 630, alt: "Grandpa" }],
  },
  twitter: { card: "summary_large_image", images: [asset("/og.png")] },
  referrer: "strict-origin-when-cross-origin",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#0a0b10" },
    { media: "(prefers-color-scheme: light)", color: "#f4f5f7" },
  ],
};

// Runs before paint so a light-mode visitor never sees a dark flash.
// Its hash is added to the Content Security Policy at build time.
const themeScript = `try{var t=localStorage.getItem("grandpa-theme");if(t==="light"||(!t&&matchMedia("(prefers-color-scheme: light)").matches))document.documentElement.classList.add("light")}catch(e){}`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${display.variable} ${body.variable} ${mono.variable} ${tamil.variable} antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-dvh flex flex-col">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-card focus:px-3 focus:py-2"
        >
          Skip to content
        </a>
        <SiteHeader />
        <main id="main" className="flex-1">
          {children}
        </main>
        <SiteFooter />
        <VisitCounter />
      </body>
    </html>
  );
}
