import { PageHeader } from "../components/PageHeader";
import { EmptyState } from "../components/EmptyState";
import { Film } from "lucide-react";

export function Reference() {
  return (
    <>
      <PageHeader title="Video mẫu" subtitle="Video tham khảo sẽ được phân tích cấu trúc ở Giai đoạn 2." />
      <EmptyState
        icon={<Film size={24} />}
        title="Chưa có kết quả phân tích"
        description="Hãy nạp video mẫu trong Dashboard. Giai đoạn 2 sẽ tạo storyboard với thời điểm cảnh, nhịp dựng và âm thanh thật."
      />
    </>
  );
}
