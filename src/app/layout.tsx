import type { Metadata } from "next";
import { LocaleProvider } from "@/components/providers/LocaleProvider";
import { ThemeProvider } from "@/components/providers/ThemeProvider";
import { THEME_INIT_SCRIPT } from "@/lib/themeStore";
import "./globals.css";
import "./live.css";

export const metadata: Metadata = {
  metadataBase: new URL("https://samvay.ai"),
  title: {
    default: "SAMVAY AI — Business-Government Mediation",
    template: "%s | SAMVAY AI",
  },
  description:
    "Multilingual AI-powered business-government mediation platform for Indian businesses across GST, MSME, FSSAI, Municipal, Labour, and Environment compliance.",
  applicationName: "SAMVAY AI",
  icons: {
    icon: "/samvay-logo.svg",
  },
  openGraph: {
    type: "website",
    siteName: "SAMVAY AI",
    title: "SAMVAY AI — Business-Government Mediation",
    description:
      "Your Business. Every Department. One Conversation. Multilingual regulatory guidance, readiness, and documentation.",
    images: [
      {
        url: "/samvay-preview.svg",
        width: 1200,
        height: 630,
        alt: "SAMVAY AI — Business-Government Mediation",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "SAMVAY AI — Business-Government Mediation",
    description:
      "Your Business. Every Department. One Conversation. Multilingual regulatory guidance, readiness, and documentation.",
    images: ["/samvay-preview.svg"],
  },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="min-h-full bg-canvas text-ink">
        <ThemeProvider>
          <LocaleProvider>{children}</LocaleProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
