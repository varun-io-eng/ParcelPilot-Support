import type { ReactNode } from "react";
import Link from "next/link";
import { Package, Shield, Sparkles } from "lucide-react";
import ThemeToggle from "@/components/ThemeToggle";

interface Props {
  variant: "customer" | "ops";
  children: ReactNode;
  headerExtra?: ReactNode;
}

export default function PageShell({ variant, children, headerExtra }: Props) {
  const isCustomer = variant === "customer";

  return (
    <div className="app-shell">
      <div className="app-glow" aria-hidden />

      <header className="app-header">
        <div className="app-header-inner">
          <div className="brand-lockup">
            <div className="brand-icon">
              <Sparkles size={16} strokeWidth={2.25} />
            </div>
            <div>
              <p className="brand-name">ParcelPilot Support</p>
              <p className="brand-tag">
                {isCustomer
                  ? "Customer support · policies & orders"
                  : "Internal ops · tickets & SLAs"}
              </p>
            </div>
          </div>

          <div className="app-header-actions">
            {headerExtra}
            <ThemeToggle />
            <Link href={isCustomer ? "/ops" : "/"} className="view-switch">
              {isCustomer ? (
                <>
                  <Shield size={14} />
                  Ops view
                </>
              ) : (
                <>
                  <Package size={14} />
                  Customer view
                </>
              )}
            </Link>
          </div>
        </div>
      </header>

      <main className="app-main">{children}</main>
    </div>
  );
}
