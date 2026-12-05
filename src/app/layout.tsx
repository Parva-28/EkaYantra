import type { Metadata } from "next";
import { Suspense } from "react";
import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";
import { AppShell } from "@/components/layout/AppShell";
import "./globals.css";
import "./emerald.css";
import "./sky.css";
import "./workspace-tour.css";
import "./motion.css";

export const metadata: Metadata = {
  title: "EkaYantra — Visual Task Factory",
  description:
    "Synthetic visual task workspace for generating network-diagram reasoning checks and inspecting model evaluations.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en" suppressHydrationWarning
      data-scroll-behavior="smooth"
      className={`${GeistSans.variable} ${GeistMono.variable} h-full antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{__html: "try{document.documentElement.dataset.theme=localStorage.getItem('ekayantra-theme')==='dark'?'dark':'light'}catch{}"}} />
      </head>
      <body className="min-h-full bg-background text-foreground">
        <Suspense fallback={<div className="min-h-screen bg-background" />}>
          <AppShell>{children}</AppShell>
        </Suspense>
      </body>
    </html>
  );
}
