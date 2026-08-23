import Link from "next/link";

interface Props {
  variant: "customer" | "ops";
}

export default function AppHeader({ variant }: Props) {
  return (
    <header className="relative z-10 max-w-3xl mx-auto px-4 pt-8 pb-2 flex items-center justify-between">
      <div className="text-sm font-semibold text-white tracking-tight">
        Parcel<span className="text-brand-400">Pilot</span>
      </div>
      <Link
        href={variant === "customer" ? "/ops" : "/"}
        className="btn-ghost text-xs"
      >
        {variant === "customer" ? "Internal Ops →" : "← Customer view"}
      </Link>
    </header>
  );
}
