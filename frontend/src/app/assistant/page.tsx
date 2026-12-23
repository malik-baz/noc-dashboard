import { Suspense } from "react";
import { Assistant } from "@/components/noc/assistant";

export default function AssistantPage() {
  return (
    <Suspense fallback={<p>Loading assistant…</p>}>
      <Assistant />
    </Suspense>
  );
}
