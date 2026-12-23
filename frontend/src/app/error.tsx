"use client";
import { Button } from "@/components/ui/button";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <section role="alert" className="rounded-lg border bg-card p-8">
      <h1 className="text-xl font-semibold">
        This view could not be displayed
      </h1>
      <p className="my-4 text-muted-foreground">
        Retry the view or check System status.
      </p>
      <Button onClick={reset}>Retry view</Button>
    </section>
  );
}
