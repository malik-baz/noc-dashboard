import Link from "next/link";
export default function NotFound() {
  return (
    <div className="p-8">
      <h1 className="mb-4 text-xl font-semibold">Page not found</h1>
      <Link className="text-primary" href="/">
        Return to overview →
      </Link>
    </div>
  );
}
