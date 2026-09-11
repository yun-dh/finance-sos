import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL("https://finance-sos.vercel.app"),
  title: "금융 SOS",
  description: "금융사기 의심 상황을 정리하고 대응 방법을 안내하는 서비스",
  openGraph: {
    title: "금융 SOS",
    description: "금융사기 의심 상황을 정리하고 대응 방법을 안내하는 서비스",
    url: "/",
    siteName: "금융 SOS",
    locale: "ko_KR",
    type: "website",
    images: [
      {
        url: "/og-home.png",
        width: 1200,
        height: 630,
        alt: "금융 SOS 홈 화면",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "금융 SOS",
    description: "금융사기 의심 상황을 정리하고 대응 방법을 안내하는 서비스",
    images: ["/og-home.png"],
  },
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
