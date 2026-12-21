import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { AppProvider } from "@/components/providers/AppProvider";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: "BuildWitness — AI-Powered Build-in-Public Intelligence Platform",
  description:
    "Turn real software engineering activity into authentic developer stories, build journals, platform-tailored posts, and honest audience analytics.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`dark ${inter.variable}`}>
      <body className="min-h-screen bg-bw-bg text-bw-text font-sans antialiased">
        <AppProvider>{children}</AppProvider>
      </body>
    </html>
  );
}
