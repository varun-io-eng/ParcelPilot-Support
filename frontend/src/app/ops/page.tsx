"use client";

import PageShell from "@/components/PageShell";
import SupportAgentCard from "@/components/SupportAgentCard";

export default function OpsPage() {
  return (
    <PageShell variant="ops">
      <SupportAgentCard mode="internal" defaultUserKey="agent" />
    </PageShell>
  );
}
