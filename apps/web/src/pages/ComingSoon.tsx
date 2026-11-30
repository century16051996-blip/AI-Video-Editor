import { PageHeader } from "../components/PageHeader";
import { EmptyState } from "../components/EmptyState";
import { ScanEye, Sparkles, Scissors, Download } from "lucide-react";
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

export const Matching = () => (
  <Soon title="AI Matching" subtitle="So khớp từng phân đoạn mẫu với cảnh nguyên liệu."
    icon={<Sparkles size={24} />} note="Dự kiến Giai đoạn 4: xếp hạng + cho phép thay thế cảnh thủ công." />
);

export const Editor = () => (
  <Soon title="Video Editor" subtitle="Chỉnh thứ tự cảnh, thời lượng, phụ đề, nhạc và chữ."
    icon={<Scissors size={24} />} note="Dự kiến Giai đoạn 5: xem trước proxy và dựng lại bằng FFmpeg." />
);

export const Export = () => (
  <Soon title="Export" subtitle="Xuất MP4 các tỷ lệ 9:16, 16:9, 1:1, 4:5 ở 1080p/1440p."
    icon={<Download size={24} />} note="Dự kiến Giai đoạn 5: tiến trình thật từ FFmpeg, có hủy tác vụ." />
);
