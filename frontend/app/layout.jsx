import "./globals.css";
export const metadata = {
  title: "Vital ClinicDesk + CareBot",
  description: "Your clinic workspace",
  icons: { icon: "/static/icon.svg" },
  manifest: "/manifest.webmanifest",
  robots: { index: false, follow: false },
};
export const viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0e6c65",
};
export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
