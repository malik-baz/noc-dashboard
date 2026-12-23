import { Suspense } from "react";
import { Alarms } from "@/components/noc/alarms";
export default function Page() {
  return (
    <Suspense>
      <Alarms />
    </Suspense>
  );
}
