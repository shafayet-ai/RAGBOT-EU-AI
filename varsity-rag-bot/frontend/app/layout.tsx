import type { Metadata } from "next";
import { AuthProvider } from "@/components/AuthProvider";
import "./globals.css";

export const metadata: Metadata = {
  title: "EU-AI | Eastern University",
  description:
    "Ask questions about Eastern University and explore the official sources behind every answer.",
  icons: {
    icon: "/eu-logo.jpg",
    apple: "/eu-logo.jpg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
