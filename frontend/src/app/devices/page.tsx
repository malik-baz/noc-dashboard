import { Suspense } from "react";
import { Devices } from "@/components/noc/devices";
export default function Page() {
  return (
    <Suspense>
      <Devices />
    </Suspense>
  );
}
