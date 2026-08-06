import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "금융 SOS",
  description: "금융사기 의심 상황을 정리하고 대응 방법을 안내하는 서비스",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
