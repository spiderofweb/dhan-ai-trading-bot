import "./globals.css";

export const metadata = {
  title: "Skydive",
  description: "Talk to your Skydive agents from iPhone.",
  applicationName: "Skydive",
  appleWebApp: {
    capable: true,
    title: "Skydive",
    statusBarStyle: "default",
  },
  icons: {
    apple: "/apple-touch-icon.png",
    icon: "/icon-192.png",
  },
  manifest: "/manifest.webmanifest",
};

export const viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#f3efe6",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
