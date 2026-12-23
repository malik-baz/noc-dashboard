import { notFound } from "next/navigation";
import { DeviceDetail } from "@/components/noc/device-detail";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!/^[1-9]\d*$/.test(id)) notFound();
  return <DeviceDetail id={id} />;
}
