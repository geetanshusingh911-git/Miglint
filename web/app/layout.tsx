import "./style.css";
export const metadata = { title: "MigLint | PostgreSQL migration lab" };
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
