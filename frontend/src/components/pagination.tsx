import Form from "next/form";
import Link from "next/link";

// Phân trang: ‹  1 … 4 5 (6) 7 8 … 417  › kèm ô nhập số trang.
// lastPage = null khi không biết trang cuối (backend chỉ đếm tới một ngưỡng): không hiện số cuối.
type Props = {
  page: number;
  lastPage: number | null;
  hasNext: boolean;
  maxPage: number;
  href: (page: number) => string;
  action: string; // đường dẫn trang danh sách (form "đến trang" gửi về đây)
  keep: Record<string, string | undefined>; // tham số giữ lại khi nhảy trang (q, group, ...)
  labels: { prev: string; next: string; goToPage: string; go: string; pagination: string };
};

const AROUND = 2; // số trang hiện hai bên trang đang xem

function pageItems(page: number, last: number | null): (number | "gap")[] {
  const end = last ?? page + AROUND;
  const items: (number | "gap")[] = [1];
  const from = Math.max(2, page - AROUND);
  const to = Math.min(end, page + AROUND);
  if (from > 2) items.push("gap");
  for (let p = from; p <= to; p++) items.push(p);
  if (last === null) items.push("gap"); // còn nữa nhưng chưa biết tới đâu
  else if (to < last) {
    if (to < last - 1) items.push("gap");
    items.push(last);
  }
  return items;
}

const circle = "flex h-10 min-w-10 items-center justify-center rounded-full px-3 text-sm font-medium transition";

export function Pagination({ page, lastPage, hasNext, maxPage, href, action, keep, labels }: Props) {
  const last = lastPage === null ? null : Math.min(lastPage, maxPage);
  if (last !== null && last <= 1) return null;
  const items = pageItems(page, last);

  return (
    <nav aria-label={labels.pagination} className="mt-10 flex flex-col items-center gap-5 border-t border-forest-900/10 pt-8">
      <div className="flex flex-wrap items-center justify-center gap-1.5">
        {page > 1 ? (
          <Link href={href(page - 1)} aria-label={labels.prev} className={`${circle} text-forest-700 hover:bg-forest-100`}>
            ‹
          </Link>
        ) : (
          <span className={`${circle} text-forest-300`}>‹</span>
        )}
        {items.map((item, i) =>
          item === "gap" ? (
            <span key={`gap-${i}`} className="px-1 text-forest-400">
              …
            </span>
          ) : item === page ? (
            <span key={item} aria-current="page" className={`${circle} bg-forest-800 text-white shadow-sm`}>
              {item}
            </span>
          ) : (
            <Link key={item} href={href(item)} className={`${circle} bg-white text-forest-800 ring-1 ring-forest-900/10 hover:bg-leaf-100 hover:ring-leaf-300`}>
              {item}
            </Link>
          ),
        )}
        {hasNext ? (
          <Link href={href(page + 1)} aria-label={labels.next} className={`${circle} text-forest-700 hover:bg-forest-100`}>
            ›
          </Link>
        ) : (
          <span className={`${circle} text-forest-300`}>›</span>
        )}
      </div>

      {/* Nhảy tới trang bất kỳ: form GET giữ nguyên bộ lọc đang chọn */}
      <Form action={action} className="flex items-center gap-2 text-sm text-forest-700">
        {Object.entries(keep).map(([name, value]) => value && <input key={name} type="hidden" name={name} value={value} />)}
        <label htmlFor="page-jump">{labels.goToPage}</label>
        <input
          id="page-jump"
          name="page"
          type="number"
          inputMode="numeric"
          min={1}
          max={last ?? maxPage}
          defaultValue={page}
          className="h-10 w-20 rounded-full border border-forest-900/15 bg-white px-3 text-center outline-none focus:border-leaf-300 focus:ring-2 focus:ring-leaf-200"
        />
        {last !== null && <span className="text-forest-500">/ {last.toLocaleString()}</span>}
        <button className="h-10 rounded-full bg-ember-500 px-4 font-medium text-white hover:bg-ember-600">{labels.go}</button>
      </Form>
    </nav>
  );
}
