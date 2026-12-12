import "./globals.css";
import Link from "next/link";

const LINKS = [
  ["/", "Overview"],
  ["/customers", "Customer Intelligence"],
  ["/segments", "Segmentation"],
  ["/churn", "Retention & Churn"],
  ["/clv", "Customer Lifetime Value"],
  ["/cohorts", "Cohort Analytics"],
  ["/products", "Product Intelligence"],
  ["/campaigns", "Campaign Studio"],
  ["/experiments", "Experimentation"],
  ["/rewards", "Reward Economics"],
];

export const metadata = {
  title: "Customer Intelligence Platform",
  description: "Supermarket intelligence dashboard prototype",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="layout">
          <nav>
            <h1>Customer Intelligence</h1>
            <p>Tenant: fictional_mart</p>
            {LINKS.map(([href, label]) => (
              <Link key={href} href={href}>
                {label}
              </Link>
            ))}
          </nav>
          <main>{children}</main>
        </div>
      </body>
    </html>
  );
}
