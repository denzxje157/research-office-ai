import type { Metadata } from "next";
import { Be_Vietnam_Pro, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const beVietnamPro = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-sans",
  display: "swap",
});

const jetBrainsMono = JetBrains_Mono({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "ResearchOffice AI — Văn phòng Đa tác tử Hỗ trợ Nghiên cứu Khoa học",
  description:
    "Hệ thống Văn phòng AI Đa tác tử trực quan 3D Isometric & Bảng kiểm toán 2D với Kiểm duyệt 2 tầng và Phê duyệt HITL.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="vi"
      className={`${beVietnamPro.variable} ${jetBrainsMono.variable}`}
    >
      <body className="font-sans bg-studio-bg text-studio-ink antialiased selection:bg-blue-100 selection:text-studio-ink overflow-hidden">
        {children}
      </body>
    </html>
  );
}
