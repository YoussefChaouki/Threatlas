import { redirect } from "next/navigation";
import { LiveFeed } from "@/components/run/live-feed";

interface Props {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ target?: string }>;
}

export default async function RunPage({ params, searchParams }: Props) {
  const { id } = await params;
  const target = (await searchParams).target?.trim();
  if (!target || target.length < 20) {
    redirect("/");
  }
  return <LiveFeed sessionId={id} target={target!} />;
}
