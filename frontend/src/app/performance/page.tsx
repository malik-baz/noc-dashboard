import { Suspense } from "react";
import { Performance } from "@/components/noc/performance";
export default function Page() {
  return (
    <Suspense>
      <Performance />
    </Suspense>
  );
}
