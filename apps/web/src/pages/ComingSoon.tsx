import { PageHeader } from "../components/PageHeader";
import { EmptyState } from "../components/EmptyState";
import { ScanEye } from "lucide-react";
import type { ReactNode } from "react";

function Soon({ title, subtitle, note, icon }: { title: string; subtitle: string; note: string; icon: ReactNode }) {
  return (
    <>
      <PageHeader title={title} subtitle={subtitle} />
      <EmptyState icon={icon} title="Chưa triển khai ở Giai đoạn 1" description={note} />
    </>
  );
}

export const Analysis = () => (
  <Soon title="Phân tích video" subtitle="Storyboard, chuyển cảnh, đối tượng, lời thoại và nhạc nền."
    icon={<ScanEye size={24} />} note="Dự kiến Giai đoạn 2: OpenCV + FFmpeg, có thể bổ sung Whisper/VLM ở Giai đoạn 4." />
);
