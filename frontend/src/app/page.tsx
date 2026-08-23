"use client";

import PageShell from "@/components/PageShell";
import SupportAgentCard from "@/components/SupportAgentCard";

export default function HomePage() {
  return (
    <PageShell variant="customer">
      <SupportAgentCard mode="customer" defaultUserKey="northstar" />
    </PageShell>
  );
}
